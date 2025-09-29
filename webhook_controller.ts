import { Request, Response, NextFunction } from 'express';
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
