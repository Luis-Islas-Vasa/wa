import { Response, NextFunction } from 'express';
import { PrismaClient } from '@prisma/client';
import { AuthRequest } from '../types/auth';

const prisma = new PrismaClient();

export class ConversationController {
  // GET /api/conversations - Listar conversaciones
  static async getAll(req: AuthRequest, res: Response, next: NextFunction) {
    try {
      const { 
        page = 1, 
        limit = 20, 
        status, 
        assignedTo, 
        whatsappAccountId,
        search 
      } = req.query;

      const skip = (Number(page) - 1) * Number(limit);

      const where: any = {
        tenantId: req.user!.tenantId
      };

      // Filtros
      if (status) {
        where.status = status;
      }

      if (assignedTo) {
        where.assignedTo = assignedTo;
      }

      if (whatsappAccountId) {
        where.whatsappAccountId = whatsappAccountId;
      }

      if (search) {
        where.OR = [
          { customerName: { contains: search as string, mode: 'insensitive' } },
          { customerPhone: { contains: search as string, mode: 'insensitive' } }
        ];
      }

      // Si es agente, solo ver conversaciones asignadas
      if (req.user!.role === 'AGENT') {
        where.assignedTo = req.user!.userId;
      }

      const [conversations, total] = await Promise.all([
        prisma.conversation.findMany({
          where,
          skip,
          take: Number(limit),
          include: {
            assignedUser: {
              select: {
                id: true,
                name: true,
                email: true
              }
            },
            whatsappAccount: {
              select: {
                id: true,
                businessName: true,
                phoneNumber: true
              }
            },
            messages: {
              take: 1,
              orderBy: { timestamp: 'desc' },
              select: {
                id: true,
                content: true,
                direction: true,
                timestamp: true,
                messageType: true
              }
            }
          },
          orderBy: { lastMessageAt: 'desc' }
        }),
        prisma.conversation.count({ where })
      ]);

      res.json({
        success: true,
        data: {
          conversations,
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

  // GET /api/conversations/:id - Obtener conversación específica
  static async getById(req: AuthRequest, res: Response, next: NextFunction) {
    try {
      const { id } = req.params;

      const conversation = await prisma.conversation.findFirst({
        where: {
          id,
          tenantId: req.user!.tenantId,
          // Si es agente, solo puede ver sus conversaciones asignadas
          ...(req.user!.role === 'AGENT' && { assignedTo: req.user!.userId })
        },
        include: {
          assignedUser: {
            select: {
              id: true,
              name: true,
              email: true
            }
          },
          whatsappAccount: {
            select: {
              id: true,
              businessName: true,
              phoneNumber: true,
              status: true
            }
          },
          messages: {
            orderBy: { timestamp: 'asc' },
            include: {
              sentByUser: {
                select: {
                  id: true,
                  name: true
                }
              }
            }
          }
        }
      });

      if (!conversation) {
        return res.status(404).json({
          success: false,
          message: 'Conversación no encontrada'
        });
      }

      // Marcar como leída si el usuario es el asignado
      if (conversation.assignedTo === req.user!.userId && conversation.unreadCount > 0) {
        await prisma.conversation.update({
          where: { id },
          data: { unreadCount: 0 }
        });
      }

      res.json({
        success: true,
        data: { conversation }
      });
    } catch (error) {
      next(error);
    }
  }

  // PUT /api/conversations/:id/assign - Asignar conversación
  static async assign(req: AuthRequest, res: Response, next: NextFunction) {
    try {
      const { id } = req.params;
      const { assignedTo } = req.body;

      // Verificar que el usuario al que se asigna pertenece al mismo tenant
      if (assignedTo) {
        const targetUser = await prisma.user.findFirst({
          where: {
            id: assignedTo,
            tenantId: req.user!.tenantId,
            isActive: true
          }
        });

        if (!targetUser) {
          return res.status(400).json({
            success: false,
            message: 'Usuario de destino no válido'
          });
        }
      }

      const conversation = await prisma.conversation.update({
        where: {
          id,
          tenantId: req.user!.tenantId
        },
        data: {
          assignedTo,
          status: assignedTo ? 'ASSIGNED' : 'PENDING'
        },
        include: {
          assignedUser: {
            select: {
              id: true,
              name: true,
              email: true
            }
          }
        }
      });

      res.json({
        success: true,
        data: { conversation }
      });
    } catch (error) {
      next(error);
    }
  }

  // PUT /api/conversations/:id/status - Cambiar estado
  static async updateStatus(req: AuthRequest, res: Response, next: NextFunction) {
    try {
      const { id } = req.params;
      const { status } = req.body;

      const validStatuses = ['OPEN', 'PENDING', 'RESOLVED', 'ASSIGNED'];
      if (!validStatuses.includes(status)) {
        return res.status(400).json({
          success: false,
          message: 'Estado no válido'
        });
      }

      const conversation = await prisma.conversation.update({
        where: {
          id,
          tenantId: req.user!.tenantId
        },
        data: { status }
      });

      res.json({
        success: true,
        data: { conversation }
      });
    } catch (error) {
      next(error);
    }
  }

  // PUT /api/conversations/:id/tags - Actualizar tags
  static async updateTags(req: AuthRequest, res: Response, next: NextFunction) {
    try {
      const { id } = req.params;
      const { tags } = req.body;

      const conversation = await prisma.conversation.update({
        where: {
          id,
          tenantId: req.user!.tenantId
        },
        data: { tags: tags || [] }
      });

      res.json({
        success: true,
        data: { conversation }
      });
    } catch (error) {
      next(error);
    }
  }
}
