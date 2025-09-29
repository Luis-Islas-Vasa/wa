import { Response, NextFunction } from 'express';
import { PrismaClient } from '@prisma/client';
import { AuthRequest } from '../types/auth';
import { WhatsAppService } from '../services/whatsapp.service';
import { io } from '../server';

const prisma = new PrismaClient();

export class MessageController {
  // GET /api/conversations/:conversationId/messages - Obtener mensajes de una conversación
  static async getByConversation(req: AuthRequest, res: Response, next: NextFunction) {
    try {
      const { conversationId } = req.params;
      const { page = 1, limit = 50 } = req.query;
      const skip = (Number(page) - 1) * Number(limit);

      // Verificar acceso a la conversación
      const conversation = await prisma.conversation.findFirst({
        where: {
          id: conversationId,
          tenantId: req.user!.tenantId,
          ...(req.user!.role === 'AGENT' && { assignedTo: req.user!.userId })
        }
      });

      if (!conversation) {
        return res.status(404).json({
          success: false,
          message: 'Conversación no encontrada'
        });
      }

      const [messages, total] = await Promise.all([
        prisma.message.findMany({
          where: {
            conversationId,
            tenantId: req.user!.tenantId
          },
          skip,
          take: Number(limit),
          include: {
            sentByUser: {
              select: {
                id: true,
                name: true,
                email: true
              }
            }
          },
          orderBy: { timestamp: 'desc' }
        }),
        prisma.message.count({
          where: {
            conversationId,
            tenantId: req.user!.tenantId
          }
        })
      ]);

      res.json({
        success: true,
        data: {
          messages: messages.reverse(), // Mostrar en orden cronológico
          pagination: {
            total,
            pages: Math.ceil(total / Number(limit)),
            current: Number(page),
            limit: Number(limit)
          }
        }
      });
    } catch (error) {
      next(error);
    }
  }

  // POST /api/conversations/:conversationId/messages - Enviar mensaje
  static async send(req: AuthRequest, res: Response, next: NextFunction) {
    try {
      const { conversationId } = req.params;
      const { content, messageType = 'TEXT' } = req.body;

      if (!content) {
        return res.status(400).json({
          success: false,
          message: 'Contenido del mensaje es requerido'
        });
      }

      // Verificar acceso a la conversación
      const conversation = await prisma.conversation.findFirst({
        where: {
          id: conversationId,
          tenantId: req.user!.tenantId,
          ...(req.user!.role === 'AGENT' && { assignedTo: req.user!.userId })
        },
        include: {
          whatsappAccount: true
        }
      });

      if (!conversation) {
        return res.status(404).json({
          success: false,
          message: 'Conversación no encontrada'
        });
      }

      // Verificar que la cuenta WhatsApp esté activa
      if (conversation.whatsappAccount.status !== 'ACTIVE') {
        return res.status(400).json({
          success: false,
          message: 'Cuenta WhatsApp no está activa'
        });
      }

      // Verificar límites diarios
      if (conversation.whatsappAccount.usedToday >= conversation.whatsappAccount.dailyLimit) {
        return res.status(429).json({
          success: false,
          message: 'Límite diario de mensajes alcanzado'
        });
      }

      // Crear mensaje en la base de datos
      const message = await prisma.message.create({
        data: {
          tenantId: req.user!.tenantId,
          conversationId,
          direction: 'OUTBOUND',
          messageType,
          content: typeof content === 'string' ? { text: content } : content,
          sentBy: req.user!.userId,
          timestamp: new Date(),
          status: 'SENT'
        },
        include: {
          sentByUser: {
            select: {
              id: true,
              name: true,
              email: true
            }
          }
        }
      });

      // Enviar mensaje a WhatsApp
      try {
        const whatsappMessageId = await WhatsAppService.sendMessage(
          conversation.whatsappAccount.accessToken,
          conversation.customerPhone,
          content,
          messageType
        );

        // Actualizar mensaje con ID de WhatsApp
        await prisma.message.update({
          where: { id: message.id },
          data: { whatsappMessageId }
        });

        // Actualizar contador de uso diario
        await prisma.whatsappAccount.update({
          where: { id: conversation.whatsappAccountId },
          data: { usedToday: { increment: 1 } }
        });

        // Actualizar conversación
        await prisma.conversation.update({
          where: { id: conversationId },
          data: {
            lastMessageAt: new Date(),
            status: 'OPEN'
          }
        });

      } catch (whatsappError) {
        // Marcar mensaje como fallido
        await prisma.message.update({
          where: { id: message.id },
          data: { status: 'FAILED' }
        });

        return res.status(500).json({
          success: false,
          message: 'Error al enviar mensaje a WhatsApp',
          error: whatsappError
        });
      }

      // Emitir mensaje en tiempo real
      io.to(`tenant-${req.user!.tenantId}`).emit('new-message', {
        conversationId,
        message
      });

      res.status(201).json({
        success: true,
        data: { message }
      });
    } catch (error) {
      next(error);
    }
  }

  // PUT /api/messages/:id/status - Actualizar estado del mensaje
  static async updateStatus(req: AuthRequest, res: Response, next: NextFunction) {
    try {
      const { id } = req.params;
      const { status } = req.body;

      const validStatuses = ['SENT', 'DELIVERED', 'READ', 'FAILED'];
      if (!validStatuses.includes(status)) {
        return res.status(400).json({
          success: false,
          message: 'Estado no válido'
        });
      }

      const message = await prisma.message.update({
        where: {
          id,
          tenantId: req.user!.tenantId
        },
        data: { status }
      });

      // Emitir actualización en tiempo real
      io.to(`tenant-${req.user!.tenantId}`).emit('message-status-update', {
        messageId: id,
        status
      });

      res.json({
        success: true,
        data: { message }
      });
    } catch (error) {
      next(error);
    }
  }
}
