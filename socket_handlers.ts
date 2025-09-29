import { Server as SocketIOServer } from 'socket.io';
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
