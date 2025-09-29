# PASO 4: SERVICIO WHATSAPP API Y SOCKET.IO
print("📡 CREANDO SERVICIO WHATSAPP API Y SOCKET.IO")
print("=" * 50)

# 8. Servicio WhatsApp Business API
whatsapp_service = '''import axios from 'axios';

export class WhatsAppService {
  private static readonly BASE_URL = 'https://graph.facebook.com';
  private static readonly API_VERSION = process.env.WHATSAPP_API_VERSION || 'v17.0';

  // Enviar mensaje de texto
  static async sendMessage(
    accessToken: string,
    phoneNumber: string,
    content: any,
    messageType: string = 'text'
  ): Promise<string> {
    try {
      const url = `${this.BASE_URL}/${this.API_VERSION}/${process.env.WHATSAPP_PHONE_NUMBER_ID}/messages`;
      
      let messageData: any = {
        messaging_product: 'whatsapp',
        to: phoneNumber.replace('+', ''),
        type: messageType.toLowerCase()
      };

      // Construir el payload según el tipo de mensaje
      switch (messageType.toLowerCase()) {
        case 'text':
          messageData.text = {
            body: typeof content === 'string' ? content : content.text
          };
          break;

        case 'template':
          messageData.template = {
            name: content.templateName,
            language: { code: content.language || 'es' },
            ...(content.components && { components: content.components })
          };
          break;

        case 'image':
          messageData.image = {
            link: content.url,
            ...(content.caption && { caption: content.caption })
          };
          break;

        case 'document':
          messageData.document = {
            link: content.url,
            ...(content.filename && { filename: content.filename }),
            ...(content.caption && { caption: content.caption })
          };
          break;

        case 'audio':
          messageData.audio = {
            link: content.url
          };
          break;

        case 'video':
          messageData.video = {
            link: content.url,
            ...(content.caption && { caption: content.caption })
          };
          break;

        default:
          throw new Error(`Tipo de mensaje no soportado: ${messageType}`);
      }

      const response = await axios.post(url, messageData, {
        headers: {
          'Authorization': `Bearer ${accessToken}`,
          'Content-Type': 'application/json'
        },
        timeout: 30000
      });

      if (response.data && response.data.messages && response.data.messages[0]) {
        return response.data.messages[0].id;
      }

      throw new Error('Respuesta inválida de WhatsApp API');

    } catch (error: any) {
      console.error('Error enviando mensaje WhatsApp:', error.response?.data || error.message);
      throw new Error(
        error.response?.data?.error?.message || 
        'Error al enviar mensaje a WhatsApp API'
      );
    }
  }

  // Verificar token de acceso
  static async verifyToken(accessToken: string, phoneNumberId: string): Promise<boolean> {
    try {
      const url = `${this.BASE_URL}/${this.API_VERSION}/${phoneNumberId}`;
      
      const response = await axios.get(url, {
        headers: {
          'Authorization': `Bearer ${accessToken}`
        },
        timeout: 10000
      });

      return response.status === 200 && response.data.id === phoneNumberId;

    } catch (error) {
      console.error('Error verificando token WhatsApp:', error);
      return false;
    }
  }

  // Probar conexión
  static async testConnection(accessToken: string, phoneNumberId: string): Promise<boolean> {
    try {
      const url = `${this.BASE_URL}/${this.API_VERSION}/${phoneNumberId}`;
      
      const response = await axios.get(url, {
        headers: {
          'Authorization': `Bearer ${accessToken}`
        },
        timeout: 10000
      });

      return response.status === 200;

    } catch (error) {
      console.error('Error probando conexión WhatsApp:', error);
      return false;
    }
  }

  // Obtener información de la cuenta
  static async getAccountInfo(accessToken: string, phoneNumberId: string): Promise<any> {
    try {
      const url = `${this.BASE_URL}/${this.API_VERSION}/${phoneNumberId}`;
      
      const response = await axios.get(url, {
        headers: {
          'Authorization': `Bearer ${accessToken}`
        },
        params: {
          fields: 'id,display_phone_number,verified_name,quality_rating'
        },
        timeout: 10000
      });

      return response.data;

    } catch (error: any) {
      console.error('Error obteniendo info de cuenta WhatsApp:', error.response?.data || error.message);
      throw new Error('Error al obtener información de la cuenta');
    }
  }

  // Obtener templates disponibles
  static async getTemplates(accessToken: string, businessAccountId: string): Promise<any[]> {
    try {
      const url = `${this.BASE_URL}/${this.API_VERSION}/${businessAccountId}/message_templates`;
      
      const response = await axios.get(url, {
        headers: {
          'Authorization': `Bearer ${accessToken}`
        },
        params: {
          fields: 'id,name,status,language,category,components'
        },
        timeout: 15000
      });

      return response.data.data || [];

    } catch (error: any) {
      console.error('Error obteniendo templates WhatsApp:', error.response?.data || error.message);
      throw new Error('Error al obtener templates');
    }
  }

  // Marcar mensaje como leído
  static async markAsRead(accessToken: string, phoneNumberId: string, messageId: string): Promise<void> {
    try {
      const url = `${this.BASE_URL}/${this.API_VERSION}/${phoneNumberId}/messages`;
      
      await axios.post(url, {
        messaging_product: 'whatsapp',
        status: 'read',
        message_id: messageId
      }, {
        headers: {
          'Authorization': `Bearer ${accessToken}`,
          'Content-Type': 'application/json'
        },
        timeout: 10000
      });

    } catch (error: any) {
      console.error('Error marcando mensaje como leído:', error.response?.data || error.message);
      // No lanzar error ya que esto no es crítico
    }
  }

  // Verificar webhook (para configuración inicial)
  static verifyWebhook(mode: string, token: string, challenge: string): string | null {
    const verifyToken = process.env.WHATSAPP_VERIFY_TOKEN;
    
    if (mode === 'subscribe' && token === verifyToken) {
      return challenge;
    }
    
    return null;
  }
}
'''

# 9. Socket.io Handlers
socket_handlers = '''import { Server as SocketIOServer } from 'socket.io';
import jwt from 'jsonwebtoken';
import { PrismaClient } from '@prisma/client';

const prisma = new PrismaClient();

export class SocketHandlers {
  static setupHandlers(io: SocketIOServer) {
    // Middleware de autenticación para Socket.io
    io.use(async (socket, next) => {
      try {
        const token = socket.handshake.auth.token;
        
        if (!token) {
          return next(new Error('Token requerido'));
        }

        // Verificar token JWT
        const decoded = jwt.verify(token, process.env.JWT_SECRET!) as any;
        
        // Verificar que el usuario existe y está activo
        const user = await prisma.user.findUnique({
          where: { id: decoded.userId },
          include: { tenant: true }
        });

        if (!user || !user.isActive) {
          return next(new Error('Usuario inválido o inactivo'));
        }

        // Agregar información del usuario al socket
        socket.data.user = {
          userId: decoded.userId,
          tenantId: decoded.tenantId,
          email: decoded.email,
          role: decoded.role,
          permissions: decoded.permissions || []
        };

        next();
      } catch (error) {
        next(new Error('Token inválido'));
      }
    });

    // Conexión de usuario
    io.on('connection', (socket) => {
      const user = socket.data.user;
      console.log(`Usuario conectado: ${user.email} (${user.role})`);

      // Unirse a la sala del tenant
      if (user.tenantId) {
        socket.join(`tenant-${user.tenantId}`);
      }

      // Super admin puede unirse a todas las salas
      if (user.role === 'SUPER_ADMIN') {
        socket.join('super-admin');
      }

      // Unirse a conversaciones asignadas (para agentes)
      if (user.role === 'AGENT') {
        socket.on('join-conversations', async (conversationIds: string[]) => {
          try {
            // Verificar que el agente tiene acceso a estas conversaciones
            const conversations = await prisma.conversation.findMany({
              where: {
                id: { in: conversationIds },
                tenantId: user.tenantId,
                assignedTo: user.userId
              },
              select: { id: true }
            });

            conversations.forEach(conv => {
              socket.join(`conversation-${conv.id}`);
            });

            socket.emit('conversations-joined', conversations.map(c => c.id));
          } catch (error) {
            socket.emit('error', { message: 'Error al unirse a conversaciones' });
          }
        });
      }

      // Manejar typing indicator
      socket.on('typing-start', (data: { conversationId: string }) => {
        socket.to(`conversation-${data.conversationId}`).emit('user-typing', {
          userId: user.userId,
          conversationId: data.conversationId,
          isTyping: true
        });
      });

      socket.on('typing-stop', (data: { conversationId: string }) => {
        socket.to(`conversation-${data.conversationId}`).emit('user-typing', {
          userId: user.userId,
          conversationId: data.conversationId,
          isTyping: false
        });
      });

      // Manejar cambio de estado de conversación
      socket.on('conversation-status-change', async (data: { conversationId: string, status: string }) => {
        try {
          // Verificar permisos
          if (!user.permissions.includes('manage_conversations') && user.role !== 'SUPER_ADMIN') {
            socket.emit('error', { message: 'Permisos insuficientes' });
            return;
          }

          // Actualizar estado en base de datos
          const conversation = await prisma.conversation.update({
            where: {
              id: data.conversationId,
              tenantId: user.tenantId
            },
            data: { status: data.status },
            include: {
              assignedUser: {
                select: { id: true, name: true }
              }
            }
          });

          // Emitir a todos los usuarios del tenant
          io.to(`tenant-${user.tenantId}`).emit('conversation-updated', {
            conversationId: data.conversationId,
            status: data.status,
            updatedBy: user.userId
          });

        } catch (error) {
          socket.emit('error', { message: 'Error al actualizar conversación' });
        }
      });

      // Manejar asignación de conversación
      socket.on('assign-conversation', async (data: { conversationId: string, assignedTo: string | null }) => {
        try {
          // Verificar permisos
          if (user.role !== 'ADMIN' && user.role !== 'SUPER_ADMIN') {
            socket.emit('error', { message: 'Permisos insuficientes' });
            return;
          }

          // Si se asigna a alguien, verificar que pertenezca al tenant
          if (data.assignedTo) {
            const targetUser = await prisma.user.findFirst({
              where: {
                id: data.assignedTo,
                tenantId: user.tenantId,
                isActive: true
              }
            });

            if (!targetUser) {
              socket.emit('error', { message: 'Usuario de destino no válido' });
              return;
            }
          }

          // Actualizar asignación
          const conversation = await prisma.conversation.update({
            where: {
              id: data.conversationId,
              tenantId: user.tenantId
            },
            data: {
              assignedTo: data.assignedTo,
              status: data.assignedTo ? 'ASSIGNED' : 'PENDING'
            },
            include: {
              assignedUser: {
                select: { id: true, name: true, email: true }
              }
            }
          });

          // Emitir a todos los usuarios del tenant
          io.to(`tenant-${user.tenantId}`).emit('conversation-assigned', {
            conversationId: data.conversationId,
            assignedTo: data.assignedTo,
            assignedUser: conversation.assignedUser,
            assignedBy: user.userId
          });

        } catch (error) {
          socket.emit('error', { message: 'Error al asignar conversación' });
        }
      });

      // Manejar desconexión
      socket.on('disconnect', () => {
        console.log(`Usuario desconectado: ${user.email}`);
      });

      // Enviar estado inicial
      socket.emit('connected', {
        userId: user.userId,
        tenantId: user.tenantId,
        role: user.role
      });
    });

    // Funciones para emitir eventos desde otros módulos
    io.emitNewMessage = (tenantId: string, conversationId: string, message: any) => {
      io.to(`tenant-${tenantId}`).emit('new-message', {
        conversationId,
        message
      });
    };

    io.emitConversationUpdate = (tenantId: string, conversationId: string, update: any) => {
      io.to(`tenant-${tenantId}`).emit('conversation-updated', {
        conversationId,
        ...update
      });
    };

    io.emitMessageStatusUpdate = (tenantId: string, messageId: string, status: string) => {
      io.to(`tenant-${tenantId}`).emit('message-status-update', {
        messageId,
        status
      });
    };

    return io;
  }
}
'''

# 10. Rutas de API principales
api_routes = '''import { Router } from 'express';
import { AuthController } from '../controllers/auth.controller';
import { TenantController } from '../controllers/tenant.controller';
import { ConversationController } from '../controllers/conversation.controller';
import { MessageController } from '../controllers/message.controller';
import { WhatsAppAccountController } from '../controllers/whatsapp-account.controller';
import { 
  authenticateToken, 
  setTenantContext, 
  requireRole, 
  requirePermission,
  requireTenantAccess 
} from '../middleware/auth.middleware';

const router = Router();

// ===== RUTAS DE AUTENTICACIÓN =====
router.post('/auth/login', AuthController.login);
router.post('/auth/refresh', AuthController.refresh);
router.get('/auth/me', authenticateToken, AuthController.me);
router.post('/auth/logout', authenticateToken, AuthController.logout);
router.put('/auth/change-password', authenticateToken, AuthController.changePassword);

// ===== RUTAS DE TENANTS (Solo Super Admin) =====
router.get('/tenants', 
  authenticateToken, 
  requireRole(['SUPER_ADMIN']), 
  TenantController.getAll
);

router.get('/tenants/:id', 
  authenticateToken, 
  requireRole(['SUPER_ADMIN']), 
  TenantController.getById
);

router.post('/tenants', 
  authenticateToken, 
  requireRole(['SUPER_ADMIN']), 
  TenantController.create
);

router.put('/tenants/:id', 
  authenticateToken, 
  requireRole(['SUPER_ADMIN']), 
  TenantController.update
);

router.delete('/tenants/:id', 
  authenticateToken, 
  requireRole(['SUPER_ADMIN']), 
  TenantController.delete
);

router.get('/tenants/:id/stats', 
  authenticateToken, 
  requireRole(['SUPER_ADMIN', 'ADMIN']), 
  TenantController.getStats
);

// ===== RUTAS DE CUENTAS WHATSAPP =====
router.get('/whatsapp-accounts', 
  authenticateToken, 
  setTenantContext,
  requirePermission('manage_accounts'),
  WhatsAppAccountController.getAll
);

router.get('/whatsapp-accounts/:id', 
  authenticateToken, 
  setTenantContext,
  requirePermission('manage_accounts'),
  WhatsAppAccountController.getById
);

router.post('/whatsapp-accounts', 
  authenticateToken, 
  setTenantContext,
  requirePermission('manage_accounts'),
  WhatsAppAccountController.create
);

router.put('/whatsapp-accounts/:id', 
  authenticateToken, 
  setTenantContext,
  requirePermission('manage_accounts'),
  WhatsAppAccountController.update
);

router.delete('/whatsapp-accounts/:id', 
  authenticateToken, 
  setTenantContext,
  requirePermission('manage_accounts'),
  WhatsAppAccountController.delete
);

router.post('/whatsapp-accounts/:id/test', 
  authenticateToken, 
  setTenantContext,
  requirePermission('manage_accounts'),
  WhatsAppAccountController.testConnection
);

// ===== RUTAS DE CONVERSACIONES =====
router.get('/conversations', 
  authenticateToken, 
  setTenantContext,
  requirePermission('manage_conversations'),
  ConversationController.getAll
);

router.get('/conversations/:id', 
  authenticateToken, 
  setTenantContext,
  requirePermission('manage_conversations'),
  ConversationController.getById
);

router.put('/conversations/:id/assign', 
  authenticateToken, 
  setTenantContext,
  requireRole(['ADMIN', 'SUPER_ADMIN']),
  ConversationController.assign
);

router.put('/conversations/:id/status', 
  authenticateToken, 
  setTenantContext,
  requirePermission('manage_conversations'),
  ConversationController.updateStatus
);

router.put('/conversations/:id/tags', 
  authenticateToken, 
  setTenantContext,
  requirePermission('manage_conversations'),
  ConversationController.updateTags
);

// ===== RUTAS DE MENSAJES =====
router.get('/conversations/:conversationId/messages', 
  authenticateToken, 
  setTenantContext,
  requirePermission('manage_conversations'),
  MessageController.getByConversation
);

router.post('/conversations/:conversationId/messages', 
  authenticateToken, 
  setTenantContext,
  requirePermission('send_messages'),
  MessageController.send
);

router.put('/messages/:id/status', 
  authenticateToken, 
  setTenantContext,
  MessageController.updateStatus
);

export default router;
'''

# Escribir archivos
with open("whatsapp_service.ts", "w") as f:
    f.write(whatsapp_service)

with open("socket_handlers.ts", "w") as f:
    f.write(socket_handlers)

with open("api_routes.ts", "w") as f:
    f.write(api_routes)

print("✅ Servicio WhatsApp Business API creado")
print("✅ Socket.io Handlers creados")
print("✅ Rutas de API completas creadas")
print("\nCaracterísticas implementadas:")
print("  - Integración completa con WhatsApp Business API")
print("  - Envío de mensajes (texto, imágenes, documentos, templates)")
print("  - Verificación de tokens y conexiones")
print("  - Socket.io con autenticación JWT")
print("  - Salas por tenant y conversaciones")
print("  - Typing indicators y eventos en tiempo real")
print("  - Rutas protegidas con roles y permisos")
print("  - Middleware multi-tenant")