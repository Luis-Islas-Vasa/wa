import axios from 'axios';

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
