# PASO 1: COMPLETAR BACKEND API COMPLETO
print("🚀 CREANDO BACKEND API COMPLETO")
print("=" * 50)

# 1. Controladores de Autenticación
auth_controller = '''import { Request, Response, NextFunction } from 'express';
import bcrypt from 'bcryptjs';
import jwt from 'jsonwebtoken';
import { PrismaClient } from '@prisma/client';
import { AuthRequest } from '../types/auth';

const prisma = new PrismaClient();

export class AuthController {
  // Login
  static async login(req: Request, res: Response, next: NextFunction) {
    try {
      const { email, password, role } = req.body;

      // Validar campos requeridos
      if (!email || !password) {
        return res.status(400).json({
          success: false,
          message: 'Email y contraseña son requeridos'
        });
      }

      // Buscar usuario
      const user = await prisma.user.findUnique({
        where: { email },
        include: { tenant: true }
      });

      if (!user || !user.isActive) {
        return res.status(401).json({
          success: false,
          message: 'Credenciales inválidas'
        });
      }

      // Verificar contraseña
      const isValidPassword = await bcrypt.compare(password, user.passwordHash);
      if (!isValidPassword) {
        return res.status(401).json({
          success: false,
          message: 'Credenciales inválidas'
        });
      }

      // Verificar rol si se especifica
      if (role && user.role !== role) {
        return res.status(403).json({
          success: false,
          message: 'Rol no autorizado'
        });
      }

      // Generar tokens
      const accessToken = jwt.sign(
        {
          userId: user.id,
          tenantId: user.tenantId,
          email: user.email,
          role: user.role,
          permissions: user.permissions
        },
        process.env.JWT_SECRET!,
        { expiresIn: process.env.JWT_EXPIRES_IN || '24h' }
      );

      const refreshToken = jwt.sign(
        { userId: user.id },
        process.env.JWT_SECRET!,
        { expiresIn: process.env.JWT_REFRESH_EXPIRES_IN || '7d' }
      );

      // Actualizar último login
      await prisma.user.update({
        where: { id: user.id },
        data: { lastLogin: new Date() }
      });

      // Respuesta
      res.json({
        success: true,
        data: {
          user: {
            id: user.id,
            email: user.email,
            name: user.name,
            role: user.role,
            tenantId: user.tenantId,
            tenant: user.tenant,
            permissions: user.permissions
          },
          accessToken,
          refreshToken
        }
      });

    } catch (error) {
      next(error);
    }
  }

  // Refresh Token
  static async refresh(req: Request, res: Response, next: NextFunction) {
    try {
      const { refreshToken } = req.body;

      if (!refreshToken) {
        return res.status(400).json({
          success: false,
          message: 'Refresh token requerido'
        });
      }

      // Verificar refresh token
      const decoded = jwt.verify(refreshToken, process.env.JWT_SECRET!) as any;
      
      // Buscar usuario
      const user = await prisma.user.findUnique({
        where: { id: decoded.userId },
        include: { tenant: true }
      });

      if (!user || !user.isActive) {
        return res.status(401).json({
          success: false,
          message: 'Usuario no válido'
        });
      }

      // Generar nuevo access token
      const accessToken = jwt.sign(
        {
          userId: user.id,
          tenantId: user.tenantId,
          email: user.email,
          role: user.role,
          permissions: user.permissions
        },
        process.env.JWT_SECRET!,
        { expiresIn: process.env.JWT_EXPIRES_IN || '24h' }
      );

      res.json({
        success: true,
        data: { accessToken }
      });

    } catch (error) {
      next(error);
    }
  }

  // Get Current User
  static async me(req: AuthRequest, res: Response, next: NextFunction) {
    try {
      const user = await prisma.user.findUnique({
        where: { id: req.user!.userId },
        include: { tenant: true },
        select: {
          id: true,
          email: true,
          name: true,
          role: true,
          tenantId: true,
          tenant: true,
          permissions: true,
          lastLogin: true,
          createdAt: true
        }
      });

      if (!user) {
        return res.status(404).json({
          success: false,
          message: 'Usuario no encontrado'
        });
      }

      res.json({
        success: true,
        data: { user }
      });

    } catch (error) {
      next(error);
    }
  }

  // Logout
  static async logout(req: AuthRequest, res: Response, next: NextFunction) {
    try {
      // En una implementación completa, aquí invalidarías el token en Redis
      res.json({
        success: true,
        message: 'Logout exitoso'
      });
    } catch (error) {
      next(error);
    }
  }

  // Change Password
  static async changePassword(req: AuthRequest, res: Response, next: NextFunction) {
    try {
      const { currentPassword, newPassword } = req.body;
      const userId = req.user!.userId;

      // Validar campos
      if (!currentPassword || !newPassword) {
        return res.status(400).json({
          success: false,
          message: 'Contraseña actual y nueva son requeridas'
        });
      }

      // Buscar usuario
      const user = await prisma.user.findUnique({
        where: { id: userId }
      });

      if (!user) {
        return res.status(404).json({
          success: false,
          message: 'Usuario no encontrado'
        });
      }

      // Verificar contraseña actual
      const isValidPassword = await bcrypt.compare(currentPassword, user.passwordHash);
      if (!isValidPassword) {
        return res.status(400).json({
          success: false,
          message: 'Contraseña actual incorrecta'
        });
      }

      // Hash nueva contraseña
      const hashedNewPassword = await bcrypt.hash(newPassword, 10);

      // Actualizar contraseña
      await prisma.user.update({
        where: { id: userId },
        data: { passwordHash: hashedNewPassword }
      });

      res.json({
        success: true,
        message: 'Contraseña actualizada exitosamente'
      });

    } catch (error) {
      next(error);
    }
  }
}
'''

# 2. Middleware de JWT y Multi-tenant
auth_middleware = '''import { Request, Response, NextFunction } from 'express';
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
'''

# 3. Tipos TypeScript
auth_types = '''export interface LoginDto {
  email: string;
  password: string;
  role?: string;
}

export interface ChangePasswordDto {
  currentPassword: string;
  newPassword: string;
}

export interface RefreshTokenDto {
  refreshToken: string;
}

export interface AuthResponse {
  success: boolean;
  data: {
    user: {
      id: string;
      email: string;
      name: string;
      role: string;
      tenantId: string | null;
      tenant?: any;
      permissions: string[];
    };
    accessToken: string;
    refreshToken: string;
  };
}

export interface UserPayload {
  userId: string;
  tenantId: string | null;
  email: string;
  role: string;
  permissions: string[];
}

export interface AuthRequest extends Request {
  user?: UserPayload;
}
'''

# Escribir archivos del backend
with open("auth_controller.ts", "w") as f:
    f.write(auth_controller)

with open("auth_middleware.ts", "w") as f:
    f.write(auth_middleware)

with open("auth_types.ts", "w") as f:
    f.write(auth_types)

print("✅ Controlador de Autenticación creado")
print("✅ Middleware de JWT y Multi-tenant creado")
print("✅ Tipos TypeScript creados")
print("\nCaracterísticas implementadas:")
print("  - Login con verificación de rol")
print("  - Refresh token")
print("  - Cambio de contraseña")
print("  - Middleware de autenticación JWT")
print("  - Contexto multi-tenant con RLS")
print("  - Verificación de roles y permisos")
print("  - Protección de rutas por tenant")