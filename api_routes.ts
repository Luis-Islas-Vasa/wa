import { Router } from 'express';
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
