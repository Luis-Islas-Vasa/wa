import rateLimit from 'express-rate-limit';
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
