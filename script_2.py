# PASO 2: CONTROLADORES CRUD PARA TODAS LAS ENTIDADES
print("🔧 CREANDO CONTROLADORES CRUD COMPLETOS")
print("=" * 50)

# 4. Controlador de Tenants (Clientes)
tenant_controller = '''import { Response, NextFunction } from 'express';
import { PrismaClient } from '@prisma/client';
import { AuthRequest } from '../types/auth';

const prisma = new PrismaClient();

export class TenantController {
  // GET /api/tenants - Listar todos los tenants (solo Super Admin)
  static async getAll(req: AuthRequest, res: Response, next: NextFunction) {
    try {
      const { page = 1, limit = 10, search, status } = req.query;
      const skip = (Number(page) - 1) * Number(limit);

      const where: any = {};
      
      if (search) {
        where.OR = [
          { name: { contains: search as string, mode: 'insensitive' } },
          { slug: { contains: search as string, mode: 'insensitive' } }
        ];
      }

      if (status) {
        where.status = status;
      }

      const [tenants, total] = await Promise.all([
        prisma.tenant.findMany({
          where,
          skip,
          take: Number(limit),
          include: {
            _count: {
              select: {
                users: true,
                whatsappAccounts: true,
                conversations: true
              }
            }
          },
          orderBy: { createdAt: 'desc' }
        }),
        prisma.tenant.count({ where })
      ]);

      res.json({
        success: true,
        data: {
          tenants,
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

  // GET /api/tenants/:id - Obtener tenant específico
  static async getById(req: AuthRequest, res: Response, next: NextFunction) {
    try {
      const { id } = req.params;

      const tenant = await prisma.tenant.findUnique({
        where: { id },
        include: {
          users: {
            select: {
              id: true,
              email: true,
              name: true,
              role: true,
              isActive: true,
              lastLogin: true
            }
          },
          whatsappAccounts: {
            select: {
              id: true,
              phoneNumber: true,
              businessName: true,
              status: true,
              dailyLimit: true,
              usedToday: true
            }
          },
          _count: {
            select: {
              conversations: true,
              messages: true,
              campaigns: true
            }
          }
        }
      });

      if (!tenant) {
        return res.status(404).json({
          success: false,
          message: 'Tenant no encontrado'
        });
      }

      res.json({
        success: true,
        data: { tenant }
      });
    } catch (error) {
      next(error);
    }
  }

  // POST /api/tenants - Crear nuevo tenant
  static async create(req: AuthRequest, res: Response, next: NextFunction) {
    try {
      const { name, slug, settings } = req.body;

      // Validar campos requeridos
      if (!name || !slug) {
        return res.status(400).json({
          success: false,
          message: 'Nombre y slug son requeridos'
        });
      }

      // Verificar que el slug sea único
      const existingTenant = await prisma.tenant.findUnique({
        where: { slug }
      });

      if (existingTenant) {
        return res.status(400).json({
          success: false,
          message: 'El slug ya está en uso'
        });
      }

      const tenant = await prisma.tenant.create({
        data: {
          name,
          slug: slug.toLowerCase(),
          settings: settings || {
            timezone: 'America/Mexico_City',
            language: 'es',
            notifications: {
              email: true,
              push: true
            }
          }
        }
      });

      res.status(201).json({
        success: true,
        data: { tenant }
      });
    } catch (error) {
      next(error);
    }
  }

  // PUT /api/tenants/:id - Actualizar tenant
  static async update(req: AuthRequest, res: Response, next: NextFunction) {
    try {
      const { id } = req.params;
      const { name, slug, settings, status } = req.body;

      // Verificar que el tenant existe
      const existingTenant = await prisma.tenant.findUnique({
        where: { id }
      });

      if (!existingTenant) {
        return res.status(404).json({
          success: false,
          message: 'Tenant no encontrado'
        });
      }

      // Si se actualiza el slug, verificar que sea único
      if (slug && slug !== existingTenant.slug) {
        const slugExists = await prisma.tenant.findUnique({
          where: { slug: slug.toLowerCase() }
        });

        if (slugExists) {
          return res.status(400).json({
            success: false,
            message: 'El slug ya está en uso'
          });
        }
      }

      const updatedTenant = await prisma.tenant.update({
        where: { id },
        data: {
          ...(name && { name }),
          ...(slug && { slug: slug.toLowerCase() }),
          ...(settings && { settings }),
          ...(status && { status })
        }
      });

      res.json({
        success: true,
        data: { tenant: updatedTenant }
      });
    } catch (error) {
      next(error);
    }
  }

  // DELETE /api/tenants/:id - Eliminar tenant
  static async delete(req: AuthRequest, res: Response, next: NextFunction) {
    try {
      const { id } = req.params;

      // Verificar que el tenant existe
      const tenant = await prisma.tenant.findUnique({
        where: { id },
        include: {
          _count: {
            select: {
              users: true,
              whatsappAccounts: true,
              conversations: true
            }
          }
        }
      });

      if (!tenant) {
        return res.status(404).json({
          success: false,
          message: 'Tenant no encontrado'
        });
      }

      // Verificar que no tenga datos críticos
      if (tenant._count.conversations > 0) {
        return res.status(400).json({
          success: false,
          message: 'No se puede eliminar un tenant con conversaciones activas'
        });
      }

      await prisma.tenant.delete({
        where: { id }
      });

      res.json({
        success: true,
        message: 'Tenant eliminado exitosamente'
      });
    } catch (error) {
      next(error);
    }
  }

  // GET /api/tenants/:id/stats - Estadísticas del tenant
  static async getStats(req: AuthRequest, res: Response, next: NextFunction) {
    try {
      const { id } = req.params;
      const { period = '30d' } = req.query;

      // Calcular fecha de inicio según el período
      const now = new Date();
      const startDate = new Date();
      
      switch (period) {
        case '24h':
          startDate.setHours(now.getHours() - 24);
          break;
        case '7d':
          startDate.setDate(now.getDate() - 7);
          break;
        case '30d':
          startDate.setDate(now.getDate() - 30);
          break;
        default:
          startDate.setDate(now.getDate() - 30);
      }

      const [
        totalConversations,
        activeConversations,
        totalMessages,
        recentMessages,
        totalCampaigns,
        activeCampaigns
      ] = await Promise.all([
        prisma.conversation.count({
          where: { tenantId: id }
        }),
        prisma.conversation.count({
          where: { 
            tenantId: id,
            status: { in: ['OPEN', 'ASSIGNED'] }
          }
        }),
        prisma.message.count({
          where: { tenantId: id }
        }),
        prisma.message.count({
          where: {
            tenantId: id,
            createdAt: { gte: startDate }
          }
        }),
        prisma.campaign.count({
          where: { tenantId: id }
        }),
        prisma.campaign.count({
          where: {
            tenantId: id,
            status: { in: ['RUNNING', 'SCHEDULED'] }
          }
        })
      ]);

      res.json({
        success: true,
        data: {
          stats: {
            conversations: {
              total: totalConversations,
              active: activeConversations
            },
            messages: {
              total: totalMessages,
              recent: recentMessages
            },
            campaigns: {
              total: totalCampaigns,
              active: activeCampaigns
            }
          },
          period
        }
      });
    } catch (error) {
      next(error);
    }
  }
}
'''

# 5. Controlador de Conversaciones
conversation_controller = '''import { Response, NextFunction } from 'express';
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
'''

# Escribir archivos
with open("tenant_controller.ts", "w") as f:
    f.write(tenant_controller)

with open("conversation_controller.ts", "w") as f:
    f.write(conversation_controller)

print("✅ Controlador de Tenants (Clientes) creado")
print("✅ Controlador de Conversaciones creado") 
print("\nCaracterísticas implementadas:")
print("  - CRUD completo de tenants con paginación")
print("  - Estadísticas por tenant")
print("  - Gestión de conversaciones multi-tenant")
print("  - Asignación de conversaciones")
print("  - Filtros y búsqueda avanzada")
print("  - Control de acceso por rol")
print("  - Marcado de conversaciones como leídas")