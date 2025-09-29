import { Response, NextFunction } from 'express';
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
