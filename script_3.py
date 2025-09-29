# PASO 3: CONTROLADORES DE MENSAJES Y WHATSAPP ACCOUNTS
print("💬 CREANDO CONTROLADORES DE MENSAJES Y WHATSAPP")
print("=" * 50)

# 6. Controlador de Mensajes
message_controller = '''import { Response, NextFunction } from 'express';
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
'''

# 7. Controlador de Cuentas WhatsApp
whatsapp_account_controller = '''import { Response, NextFunction } from 'express';
import { PrismaClient } from '@prisma/client';
import { AuthRequest } from '../types/auth';
import { WhatsAppService } from '../services/whatsapp.service';

const prisma = new PrismaClient();

export class WhatsAppAccountController {
  // GET /api/whatsapp-accounts - Listar cuentas WhatsApp
  static async getAll(req: AuthRequest, res: Response, next: NextFunction) {
    try {
      const { page = 1, limit = 10, status } = req.query;
      const skip = (Number(page) - 1) * Number(limit);

      const where: any = {};

      // Si no es super admin, filtrar por tenant
      if (req.user!.role !== 'SUPER_ADMIN') {
        where.tenantId = req.user!.tenantId;
      }

      if (status) {
        where.status = status;
      }

      const [accounts, total] = await Promise.all([
        prisma.whatsappAccount.findMany({
          where,
          skip,
          take: Number(limit),
          include: {
            tenant: {
              select: {
                id: true,
                name: true,
                slug: true
              }
            },
            _count: {
              select: {
                conversations: true,
                campaigns: true
              }
            }
          },
          orderBy: { createdAt: 'desc' }
        }),
        prisma.whatsappAccount.count({ where })
      ]);

      res.json({
        success: true,
        data: {
          accounts,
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

  // GET /api/whatsapp-accounts/:id - Obtener cuenta específica
  static async getById(req: AuthRequest, res: Response, next: NextFunction) {
    try {
      const { id } = req.params;

      const where: any = { id };
      if (req.user!.role !== 'SUPER_ADMIN') {
        where.tenantId = req.user!.tenantId;
      }

      const account = await prisma.whatsappAccount.findFirst({
        where,
        include: {
          tenant: {
            select: {
              id: true,
              name: true,
              slug: true
            }
          },
          _count: {
            select: {
              conversations: true,
              campaigns: true
            }
          }
        }
      });

      if (!account) {
        return res.status(404).json({
          success: false,
          message: 'Cuenta WhatsApp no encontrada'
        });
      }

      res.json({
        success: true,
        data: { account }
      });
    } catch (error) {
      next(error);
    }
  }

  // POST /api/whatsapp-accounts - Crear cuenta WhatsApp
  static async create(req: AuthRequest, res: Response, next: NextFunction) {
    try {
      const {
        tenantId,
        phoneNumberId,
        businessAccountId,
        businessName,
        phoneNumber,
        accessToken,
        dailyLimit = 1000
      } = req.body;

      // Validar campos requeridos
      if (!phoneNumberId || !businessAccountId || !businessName || !phoneNumber || !accessToken) {
        return res.status(400).json({
          success: false,
          message: 'Todos los campos son requeridos'
        });
      }

      // Si no es super admin, usar su propio tenant
      const finalTenantId = req.user!.role === 'SUPER_ADMIN' ? tenantId : req.user!.tenantId;

      // Verificar que el tenant existe
      const tenant = await prisma.tenant.findUnique({
        where: { id: finalTenantId }
      });

      if (!tenant) {
        return res.status(400).json({
          success: false,
          message: 'Tenant no válido'
        });
      }

      // Verificar que el phoneNumberId sea único
      const existingAccount = await prisma.whatsappAccount.findFirst({
        where: { phoneNumberId }
      });

      if (existingAccount) {
        return res.status(400).json({
          success: false,
          message: 'Esta cuenta WhatsApp ya está registrada'
        });
      }

      // Verificar token con WhatsApp API
      try {
        const isValidToken = await WhatsAppService.verifyToken(accessToken, phoneNumberId);
        if (!isValidToken) {
          return res.status(400).json({
            success: false,
            message: 'Token de acceso inválido'
          });
        }
      } catch (error) {
        return res.status(400).json({
          success: false,
          message: 'Error al verificar token con WhatsApp API'
        });
      }

      const account = await prisma.whatsappAccount.create({
        data: {
          tenantId: finalTenantId,
          phoneNumberId,
          businessAccountId,
          businessName,
          phoneNumber,
          accessToken, // En producción, esto debería estar encriptado
          dailyLimit,
          status: 'ACTIVE',
          rateLimits: {
            messages_per_second: 10,
            messages_per_minute: 100,
            messages_per_hour: 1000
          }
        },
        include: {
          tenant: {
            select: {
              id: true,
              name: true,
              slug: true
            }
          }
        }
      });

      res.status(201).json({
        success: true,
        data: { account }
      });
    } catch (error) {
      next(error);
    }
  }

  // PUT /api/whatsapp-accounts/:id - Actualizar cuenta
  static async update(req: AuthRequest, res: Response, next: NextFunction) {
    try {
      const { id } = req.params;
      const {
        businessName,
        phoneNumber,
        accessToken,
        dailyLimit,
        status,
        rateLimits
      } = req.body;

      const where: any = { id };
      if (req.user!.role !== 'SUPER_ADMIN') {
        where.tenantId = req.user!.tenantId;
      }

      // Verificar que la cuenta existe
      const existingAccount = await prisma.whatsappAccount.findFirst({ where });

      if (!existingAccount) {
        return res.status(404).json({
          success: false,
          message: 'Cuenta WhatsApp no encontrada'
        });
      }

      // Si se actualiza el token, verificarlo
      if (accessToken && accessToken !== existingAccount.accessToken) {
        try {
          const isValidToken = await WhatsAppService.verifyToken(accessToken, existingAccount.phoneNumberId);
          if (!isValidToken) {
            return res.status(400).json({
              success: false,
              message: 'Token de acceso inválido'
            });
          }
        } catch (error) {
          return res.status(400).json({
            success: false,
            message: 'Error al verificar token con WhatsApp API'
          });
        }
      }

      const updatedAccount = await prisma.whatsappAccount.update({
        where: { id },
        data: {
          ...(businessName && { businessName }),
          ...(phoneNumber && { phoneNumber }),
          ...(accessToken && { accessToken }),
          ...(dailyLimit && { dailyLimit }),
          ...(status && { status }),
          ...(rateLimits && { rateLimits })
        },
        include: {
          tenant: {
            select: {
              id: true,
              name: true,
              slug: true
            }
          }
        }
      });

      res.json({
        success: true,
        data: { account: updatedAccount }
      });
    } catch (error) {
      next(error);
    }
  }

  // DELETE /api/whatsapp-accounts/:id - Eliminar cuenta
  static async delete(req: AuthRequest, res: Response, next: NextFunction) {
    try {
      const { id } = req.params;

      const where: any = { id };
      if (req.user!.role !== 'SUPER_ADMIN') {
        where.tenantId = req.user!.tenantId;
      }

      // Verificar que la cuenta existe
      const account = await prisma.whatsappAccount.findFirst({
        where,
        include: {
          _count: {
            select: {
              conversations: true,
              campaigns: true
            }
          }
        }
      });

      if (!account) {
        return res.status(404).json({
          success: false,
          message: 'Cuenta WhatsApp no encontrada'
        });
      }

      // Verificar que no tenga conversaciones activas
      if (account._count.conversations > 0) {
        return res.status(400).json({
          success: false,
          message: 'No se puede eliminar una cuenta con conversaciones activas'
        });
      }

      await prisma.whatsappAccount.delete({
        where: { id }
      });

      res.json({
        success: true,
        message: 'Cuenta WhatsApp eliminada exitosamente'
      });
    } catch (error) {
      next(error);
    }
  }

  // POST /api/whatsapp-accounts/:id/test - Probar conexión
  static async testConnection(req: AuthRequest, res: Response, next: NextFunction) {
    try {
      const { id } = req.params;

      const where: any = { id };
      if (req.user!.role !== 'SUPER_ADMIN') {
        where.tenantId = req.user!.tenantId;
      }

      const account = await prisma.whatsappAccount.findFirst({ where });

      if (!account) {
        return res.status(404).json({
          success: false,
          message: 'Cuenta WhatsApp no encontrada'
        });
      }

      try {
        const isConnected = await WhatsAppService.testConnection(account.accessToken, account.phoneNumberId);
        
        // Actualizar estado de la cuenta
        await prisma.whatsappAccount.update({
          where: { id },
          data: { status: isConnected ? 'ACTIVE' : 'ERROR' }
        });

        res.json({
          success: true,
          data: {
            isConnected,
            status: isConnected ? 'ACTIVE' : 'ERROR'
          }
        });
      } catch (error) {
        await prisma.whatsappAccount.update({
          where: { id },
          data: { status: 'ERROR' }
        });

        res.status(500).json({
          success: false,
          message: 'Error al probar conexión con WhatsApp API',
          error: error.message
        });
      }
    } catch (error) {
      next(error);
    }
  }
}
'''

# Escribir archivos
with open("message_controller.ts", "w") as f:
    f.write(message_controller)

with open("whatsapp_account_controller.ts", "w") as f:
    f.write(whatsapp_account_controller)

print("✅ Controlador de Mensajes creado")
print("✅ Controlador de Cuentas WhatsApp creado")
print("\nCaracterísticas implementadas:")
print("  - Envío de mensajes con WhatsApp Business API")
print("  - Gestión completa de cuentas WhatsApp")
print("  - Verificación de tokens y conexiones")
print("  - Control de límites diarios")
print("  - Rate limiting por cuenta")
print("  - Emisión de eventos en tiempo real")
print("  - Control de acceso multi-tenant")