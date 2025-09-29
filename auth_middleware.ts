import { Request, Response, NextFunction } from 'express';
import jwt from 'jsonwebtoken';
import { PrismaClient } from '@prisma/client';

const prisma = new PrismaClient();

export interface AuthRequest extends Request {
  user?: {
    userId: string;
    tenantId: string | null;
    email: string;
    role: string;
    permissions: string[];
  };
}

// Middleware de autenticación JWT
export const authenticateToken = async (req: AuthRequest, res: Response, next: NextFunction) => {
  try {
    const authHeader = req.headers.authorization;
    const token = authHeader && authHeader.split(' ')[1];

    if (!token) {
      return res.status(401).json({
        success: false,
        message: 'Token de acceso requerido'
      });
    }

    // Verificar token
    const decoded = jwt.verify(token, process.env.JWT_SECRET!) as any;

    // Verificar que el usuario aún exista y esté activo
    const user = await prisma.user.findUnique({
      where: { id: decoded.userId }
    });

    if (!user || !user.isActive) {
      return res.status(401).json({
        success: false,
        message: 'Token inválido o usuario inactivo'
      });
    }

    // Agregar información del usuario al request
    req.user = {
      userId: decoded.userId,
      tenantId: decoded.tenantId,
      email: decoded.email,
      role: decoded.role,
      permissions: decoded.permissions || []
    };

    next();
  } catch (error) {
    return res.status(401).json({
      success: false,
      message: 'Token inválido'
    });
  }
};

// Middleware para establecer contexto de tenant en la base de datos
export const setTenantContext = async (req: AuthRequest, res: Response, next: NextFunction) => {
  try {
    if (req.user?.tenantId) {
      // Establecer el tenant_id en la sesión de PostgreSQL para RLS
      await prisma.$executeRawUnsafe(
        `SELECT set_config('app.current_tenant_id', '${req.user.tenantId}', true)`
      );
    }
    next();
  } catch (error) {
    next(error);
  }
};

// Middleware para verificar roles
export const requireRole = (allowedRoles: string[]) => {
  return (req: AuthRequest, res: Response, next: NextFunction) => {
    if (!req.user) {
      return res.status(401).json({
        success: false,
        message: 'Usuario no autenticado'
      });
    }

    if (!allowedRoles.includes(req.user.role)) {
      return res.status(403).json({
        success: false,
        message: 'Permisos insuficientes'
      });
    }

    next();
  };
};

// Middleware para verificar permisos específicos
export const requirePermission = (requiredPermission: string) => {
  return (req: AuthRequest, res: Response, next: NextFunction) => {
    if (!req.user) {
      return res.status(401).json({
        success: false,
        message: 'Usuario no autenticado'
      });
    }

    // Super admin tiene todos los permisos
    if (req.user.role === 'SUPER_ADMIN' || req.user.permissions.includes('all')) {
      return next();
    }

    if (!req.user.permissions.includes(requiredPermission)) {
      return res.status(403).json({
        success: false,
        message: `Permiso requerido: ${requiredPermission}`
      });
    }

    next();
  };
};

// Middleware para verificar que el usuario pertenezca al tenant
export const requireTenantAccess = (req: AuthRequest, res: Response, next: NextFunction) => {
  const tenantIdFromParams = req.params.tenantId;

  if (!req.user) {
    return res.status(401).json({
      success: false,
      message: 'Usuario no autenticado'
    });
  }

  // Super admin puede acceder a cualquier tenant
  if (req.user.role === 'SUPER_ADMIN') {
    return next();
  }

  // Verificar que el usuario pertenezca al tenant solicitado
  if (req.user.tenantId !== tenantIdFromParams) {
    return res.status(403).json({
      success: false,
      message: 'Acceso denegado al tenant solicitado'
    });
  }

  next();
};
