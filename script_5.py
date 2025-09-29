# PASO 5: WEBHOOKS Y MIDDLEWARE AVANZADO
print("🔗 CREANDO WEBHOOKS Y MIDDLEWARE AVANZADO")
print("=" * 50)

# 11. Controlador de Webhooks
webhook_controller = '''import { Request, Response, NextFunction } from 'express';
import { PrismaClient } from '@prisma/client';
import { WhatsAppService } from '../services/whatsapp.service';
import { io } from '../server';

const prisma = new PrismaClient();

export class WebhookController {
  // GET /api/webhooks/whatsapp - Verificación inicial del webhook
  static verifyWebhook(req: Request, res: Response) {
    const mode = req.query['hub.mode'];
    const token = req.query['hub.verify_token'];
    const challenge = req.query['hub.challenge'];

    console.log('Verificando webhook WhatsApp:', { mode, token });

    const result = WhatsAppService.verifyWebhook(
      mode as string,
      token as string,
      challenge as string
    );

    if (result) {
      console.log('Webhook verificado exitosamente');
      res.status(200).send(result);
    } else {
      console.log('Error verificando webhook');
      res.status(403).send('Forbidden');
    }
  }

  // POST /api/webhooks/whatsapp - Recibir eventos de WhatsApp
  static async receiveWebhook(req: Request, res: Response, next: NextFunction) {
    try {
      const body = req.body;

      console.log('Webhook recibido:', JSON.stringify(body, null, 2));

      // Verificar que sea un webhook de WhatsApp válido
      if (body.object !== 'whatsapp_business_account') {
        return res.status(400).json({ error: 'Invalid webhook object' });
      }

      // Procesar cada entrada del webhook
      for (const entry of body.entry || []) {
        await WebhookController.processWebhookEntry(entry);
      }

      res.status(200).json({ success: true });
    } catch (error) {
      console.error('Error procesando webhook:', error);
      next(error);
    }
  }

  // Procesar entrada individual del webhook
  private static async processWebhookEntry(entry: any) {
    try {
      const businessAccountId = entry.id;
      
      // Procesar cambios en el webhook
      for (const change of entry.changes || []) {
        const field = change.field;
        const value = change.value;

        switch (field) {
          case 'messages':
            await WebhookController.processMessages(businessAccountId, value);
            break;
          
          case 'message_deliveries':
            await WebhookController.processMessageDeliveries(businessAccountId, value);
            break;
          
          case 'message_reads':
            await WebhookController.processMessageReads(businessAccountId, value);
            break;
          
          default:
            console.log(`Campo de webhook no manejado: ${field}`);
        }
      }
    } catch (error) {
      console.error('Error procesando entrada del webhook:', error);
    }
  }

  // Procesar mensajes entrantes
  private static async processMessages(businessAccountId: string, value: any) {
    try {
      // Encontrar la cuenta WhatsApp correspondiente
      const whatsappAccount = await prisma.whatsappAccount.findFirst({
        where: { businessAccountId },
        include: { tenant: true }
      });

      if (!whatsappAccount) {
        console.log(`Cuenta WhatsApp no encontrada para business account: ${businessAccountId}`);
        return;
      }

      // Procesar cada mensaje
      for (const message of value.messages || []) {
        await WebhookController.processIncomingMessage(whatsappAccount, message, value.contacts?.[0]);
      }

      // Procesar cambios de estado de mensajes
      for (const status of value.statuses || []) {
        await WebhookController.processMessageStatus(whatsappAccount, status);
      }

    } catch (error) {
      console.error('Error procesando mensajes:', error);
    }
  }

  // Procesar mensaje entrante individual
  private static async processIncomingMessage(
    whatsappAccount: any,
    message: any,
    contact: any
  ) {
    try {
      const customerPhone = message.from;
      const customerName = contact?.profile?.name || contact?.wa_id || customerPhone;

      // Buscar o crear conversación
      let conversation = await prisma.conversation.findFirst({
        where: {
          whatsappAccountId: whatsappAccount.id,
          customerPhone
        }
      });

      if (!conversation) {
        conversation = await prisma.conversation.create({
          data: {
            tenantId: whatsappAccount.tenantId,
            whatsappAccountId: whatsappAccount.id,
            customerPhone,
            customerName,
            status: 'OPEN',
            lastMessageAt: new Date(),
            unreadCount: 1
          }
        });
      } else {
        // Actualizar conversación existente
        conversation = await prisma.conversation.update({
          where: { id: conversation.id },
          data: {
            lastMessageAt: new Date(),
            unreadCount: { increment: 1 },
            status: conversation.status === 'RESOLVED' ? 'OPEN' : conversation.status
          }
        });
      }

      // Determinar tipo y contenido del mensaje
      const messageType = message.type?.toUpperCase() || 'TEXT';
      let content: any = {};

      switch (message.type) {
        case 'text':
          content = { text: message.text?.body };
          break;
        case 'image':
          content = {
            mediaId: message.image?.id,
            mimeType: message.image?.mime_type,
            caption: message.image?.caption
          };
          break;
        case 'document':
          content = {
            mediaId: message.document?.id,
            mimeType: message.document?.mime_type,
            filename: message.document?.filename,
            caption: message.document?.caption
          };
          break;
        case 'audio':
          content = {
            mediaId: message.audio?.id,
            mimeType: message.audio?.mime_type
          };
          break;
        case 'video':
          content = {
            mediaId: message.video?.id,
            mimeType: message.video?.mime_type,
            caption: message.video?.caption
          };
          break;
        default:
          content = { raw: message };
      }

      // Crear mensaje en la base de datos
      const newMessage = await prisma.message.create({
        data: {
          tenantId: whatsappAccount.tenantId,
          conversationId: conversation.id,
          whatsappMessageId: message.id,
          direction: 'INBOUND',
          messageType,
          content,
          status: 'DELIVERED',
          timestamp: new Date(parseInt(message.timestamp) * 1000)
        }
      });

      // Emitir mensaje en tiempo real
      if (io.emitNewMessage) {
        io.emitNewMessage(whatsappAccount.tenantId, conversation.id, {
          ...newMessage,
          conversation
        });
      }

      // Emitir actualización de conversación
      if (io.emitConversationUpdate) {
        io.emitConversationUpdate(whatsappAccount.tenantId, conversation.id, {
          lastMessageAt: conversation.lastMessageAt,
          unreadCount: conversation.unreadCount,
          status: conversation.status
        });
      }

      console.log(`Mensaje procesado: ${message.id} en conversación ${conversation.id}`);

    } catch (error) {
      console.error('Error procesando mensaje entrante:', error);
    }
  }

  // Procesar cambios de estado de mensajes
  private static async processMessageStatus(whatsappAccount: any, status: any) {
    try {
      const whatsappMessageId = status.id;
      const messageStatus = status.status?.toUpperCase();

      if (!whatsappMessageId || !messageStatus) {
        return;
      }

      // Buscar mensaje en la base de datos
      const message = await prisma.message.findFirst({
        where: {
          whatsappMessageId,
          tenantId: whatsappAccount.tenantId
        }
      });

      if (!message) {
        console.log(`Mensaje no encontrado para status update: ${whatsappMessageId}`);
        return;
      }

      // Actualizar estado del mensaje
      const updatedMessage = await prisma.message.update({
        where: { id: message.id },
        data: { status: messageStatus }
      });

      // Emitir actualización de estado en tiempo real
      if (io.emitMessageStatusUpdate) {
        io.emitMessageStatusUpdate(whatsappAccount.tenantId, message.id, messageStatus);
      }

      console.log(`Estado de mensaje actualizado: ${whatsappMessageId} -> ${messageStatus}`);

    } catch (error) {
      console.error('Error procesando estado de mensaje:', error);
    }
  }

  // Procesar entrega de mensajes
  private static async processMessageDeliveries(businessAccountId: string, value: any) {
    // Similar a processMessageStatus pero específico para entregas
    console.log('Procesando entregas de mensajes:', value);
  }

  // Procesar mensajes leídos
  private static async processMessageReads(businessAccountId: string, value: any) {
    // Similar a processMessageStatus pero específico para lecturas
    console.log('Procesando mensajes leídos:', value);
  }
}
'''

# 12. Middleware de Error Handling y Logging
error_middleware = '''import { Request, Response, NextFunction } from 'express';
import winston from 'winston';

// Configurar logger
const logger = winston.createLogger({
  level: process.env.LOG_LEVEL || 'info',
  format: winston.format.combine(
    winston.format.timestamp(),
    winston.format.errors({ stack: true }),
    winston.format.json()
  ),
  defaultMeta: { service: 'whatsapp-crm' },
  transports: [
    new winston.transports.File({ filename: 'logs/error.log', level: 'error' }),
    new winston.transports.File({ filename: 'logs/combined.log' }),
    ...(process.env.NODE_ENV !== 'production' ? [
      new winston.transports.Console({
        format: winston.format.combine(
          winston.format.colorize(),
          winston.format.simple()
        )
      })
    ] : [])
  ]
});

// Middleware de logging de requests
export const requestLogger = (req: Request, res: Response, next: NextFunction) => {
  const start = Date.now();
  
  res.on('finish', () => {
    const duration = Date.now() - start;
    const logData = {
      method: req.method,
      url: req.url,
      status: res.statusCode,
      duration: `${duration}ms`,
      userAgent: req.get('User-Agent'),
      ip: req.ip,
      userId: (req as any).user?.userId,
      tenantId: (req as any).user?.tenantId
    };

    if (res.statusCode >= 400) {
      logger.error('HTTP Error', logData);
    } else {
      logger.info('HTTP Request', logData);
    }
  });

  next();
};

// Middleware para rutas no encontradas
export const notFound = (req: Request, res: Response, next: NextFunction) => {
  const error = new Error(`Ruta no encontrada: ${req.originalUrl}`);
  logger.warn('Route not found', {
    method: req.method,
    url: req.originalUrl,
    ip: req.ip
  });
  res.status(404);
  next(error);
};

// Middleware de manejo de errores
export const errorHandler = (
  error: Error,
  req: Request,
  res: Response,
  next: NextFunction
) => {
  let statusCode = res.statusCode !== 200 ? res.statusCode : 500;
  let message = error.message;

  // Log del error
  logger.error('Application Error', {
    error: error.message,
    stack: error.stack,
    method: req.method,
    url: req.originalUrl,
    userId: (req as any).user?.userId,
    tenantId: (req as any).user?.tenantId,
    body: req.body,
    params: req.params,
    query: req.query
  });

  // Errores específicos de Prisma
  if (error.name === 'PrismaClientKnownRequestError') {
    const prismaError = error as any;
    
    switch (prismaError.code) {
      case 'P2002':
        statusCode = 400;
        message = 'Ya existe un registro con esos datos únicos';
        break;
      case 'P2025':
        statusCode = 404;
        message = 'Registro no encontrado';
        break;
      case 'P2003':
        statusCode = 400;
        message = 'Violación de restricción de clave foránea';
        break;
      default:
        statusCode = 500;
        message = 'Error en la base de datos';
    }
  }

  // Error de validación
  if (error.name === 'ValidationError') {
    statusCode = 400;
    message = 'Datos inválidos proporcionados';
  }

  // Error de JWT
  if (error.name === 'JsonWebTokenError') {
    statusCode = 401;
    message = 'Token inválido';
  }

  if (error.name === 'TokenExpiredError') {
    statusCode = 401;
    message = 'Token expirado';
  }

  // Respuesta del error
  const errorResponse: any = {
    success: false,
    message,
    ...(process.env.NODE_ENV === 'development' && {
      stack: error.stack,
      error: error
    })
  };

  res.status(statusCode).json(errorResponse);
};

// Helper para crear errores personalizados
export class AppError extends Error {
  public statusCode: number;
  public isOperational: boolean;

  constructor(message: string, statusCode: number) {
    super(message);
    this.statusCode = statusCode;
    this.isOperational = true;

    Error.captureStackTrace(this, this.constructor);
  }
}

// Helper para manejo asíncrono de errores
export const asyncHandler = (fn: Function) => (req: Request, res: Response, next: NextFunction) => {
  Promise.resolve(fn(req, res, next)).catch(next);
};

export { logger };
'''

# 13. Rate Limiter avanzado
rate_limiter = '''import rateLimit from 'express-rate-limit';
import RedisStore from 'rate-limit-redis';
import Redis from 'redis';

// Configurar Redis para rate limiting
const redisClient = Redis.createClient({
  url: process.env.REDIS_URL
});

redisClient.on('error', (err) => {
  console.error('Redis rate limiter error:', err);
});

// Rate limiter general para API
export const apiLimiter = rateLimit({
  store: new RedisStore({
    sendCommand: (...args: string[]) => redisClient.sendCommand(args),
  }),
  windowMs: parseInt(process.env.RATE_LIMIT_WINDOW_MS || '900000'), // 15 minutos
  max: parseInt(process.env.RATE_LIMIT_MAX_REQUESTS || '100'), // límite de requests por IP
  message: {
    success: false,
    message: 'Demasiadas solicitudes desde esta IP, intenta de nuevo más tarde.'
  },
  standardHeaders: true,
  legacyHeaders: false,
  keyGenerator: (req) => {
    // Usar combinación de IP y user ID si está autenticado
    const user = (req as any).user;
    return user ? `${req.ip}-${user.userId}` : req.ip;
  }
});

// Rate limiter estricto para login
export const loginLimiter = rateLimit({
  store: new RedisStore({
    sendCommand: (...args: string[]) => redisClient.sendCommand(args),
  }),
  windowMs: 15 * 60 * 1000, // 15 minutos
  max: 5, // 5 intentos de login por IP
  message: {
    success: false,
    message: 'Demasiados intentos de login fallidos, intenta de nuevo en 15 minutos.'
  },
  standardHeaders: true,
  legacyHeaders: false,
  skipSuccessfulRequests: true // No contar requests exitosos
});

// Rate limiter específico para mensajes de WhatsApp
export const whatsappMessageLimiter = rateLimit({
  store: new RedisStore({
    sendCommand: (...args: string[]) => redisClient.sendCommand(args),
  }),
  windowMs: 60 * 1000, // 1 minuto
  max: 20, // 20 mensajes por minuto por usuario
  message: {
    success: false,
    message: 'Límite de mensajes por minuto excedido.'
  },
  keyGenerator: (req) => {
    const user = (req as any).user;
    return `whatsapp-${user?.userId || req.ip}`;
  }
});

// Rate limiter para webhooks
export const webhookLimiter = rateLimit({
  windowMs: 1 * 60 * 1000, // 1 minuto
  max: 1000, // 1000 webhooks por minuto
  message: {
    success: false,
    message: 'Webhook rate limit exceeded.'
  },
  keyGenerator: (req) => {
    // Usar header de WhatsApp para identificar la fuente
    return req.get('X-Hub-Signature-256') || req.ip;
  }
});

// Middleware para verificar límites específicos por tenant
export const tenantLimiter = async (req: any, res: any, next: any) => {
  try {
    const user = req.user;
    
    if (!user || !user.tenantId) {
      return next();
    }

    // Aquí podrías implementar límites específicos por tenant
    // basados en su plan de suscripción, etc.
    
    next();
  } catch (error) {
    next(error);
  }
};
'''

# Escribir archivos
with open("webhook_controller.ts", "w") as f:
    f.write(webhook_controller)

with open("error_middleware.ts", "w") as f:
    f.write(error_middleware)

with open("rate_limiter.ts", "w") as f:
    f.write(rate_limiter)

print("✅ Controlador de Webhooks creado")
print("✅ Middleware de Error Handling y Logging creado")
print("✅ Rate Limiter avanzado creado")
print("\nCaracterísticas implementadas:")
print("  - Webhook completo para WhatsApp Business API")
print("  - Procesamiento de mensajes entrantes")
print("  - Actualización de estados de mensajes")
print("  - Logging estructurado con Winston")
print("  - Manejo de errores personalizado")
print("  - Rate limiting con Redis")
print("  - Límites específicos por endpoint")
print("  - Logs de requests y errores")