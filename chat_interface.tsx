import React, { useState, useEffect, useRef } from 'react';
import { useSocket } from '../../hooks/useSocket';
import MessageList from './MessageList';
import MessageInput from './MessageInput';
import ChatHeader from './ChatHeader';
import axios from 'axios';

interface Conversation {
  id: string;
  customerName: string;
  customerPhone: string;
  status: string;
  assignedUser?: {
    id: string;
    name: string;
  };
  whatsappAccount: {
    businessName: string;
    status: string;
  };
}

interface Message {
  id: string;
  content: any;
  direction: 'INBOUND' | 'OUTBOUND';
  messageType: string;
  timestamp: string;
  status: string;
  sentByUser?: {
    id: string;
    name: string;
  };
}

interface ChatInterfaceProps {
  conversation: Conversation;
  onConversationUpdate: (conversation: Conversation) => void;
  onToggleContactInfo: () => void;
  showContactInfo: boolean;
}

const ChatInterface: React.FC<ChatInterfaceProps> = ({
  conversation,
  onConversationUpdate,
  onToggleContactInfo,
  showContactInfo
}) => {
  const [messages, setMessages] = useState<Message[]>([]);
  const [loading, setLoading] = useState(true);
  const [sending, setSending] = useState(false);
  const [typingUsers, setTypingUsers] = useState<Set<string>>(new Set());
  const messagesEndRef = useRef<HTMLDivElement>(null);

  const { startTyping, stopTyping, changeConversationStatus, assignConversation } = useSocket({
    onNewMessage: (data) => {
      if (data.conversationId === conversation.id) {
        setMessages(prev => [...prev, data.message]);
        scrollToBottom();
      }
    },
    onMessageStatusUpdate: (data) => {
      setMessages(prev => 
        prev.map(msg => 
          msg.id === data.messageId 
            ? { ...msg, status: data.status }
            : msg
        )
      );
    },
    onUserTyping: (data) => {
      if (data.conversationId === conversation.id) {
        setTypingUsers(prev => {
          const newSet = new Set(prev);
          if (data.isTyping) {
            newSet.add(data.userId);
          } else {
            newSet.delete(data.userId);
          }
          return newSet;
        });

        // Limpiar indicador después de 3 segundos
        if (data.isTyping) {
          setTimeout(() => {
            setTypingUsers(prev => {
              const newSet = new Set(prev);
              newSet.delete(data.userId);
              return newSet;
            });
          }, 3000);
        }
      }
    }
  });

  const scrollToBottom = () => {
    messagesEndRef.current?.scrollIntoView({ behavior: 'smooth' });
  };

  const loadMessages = async () => {
    try {
      setLoading(true);
      const response = await axios.get(`/api/conversations/${conversation.id}/messages`);

      if (response.data.success) {
        setMessages(response.data.data.messages);
        setTimeout(scrollToBottom, 100);
      }
    } catch (error) {
      console.error('Error cargando mensajes:', error);
    } finally {
      setLoading(false);
    }
  };

  const sendMessage = async (content: string, messageType: string = 'TEXT') => {
    if (!content.trim() || sending) return;

    try {
      setSending(true);
      stopTyping(conversation.id);

      const response = await axios.post(`/api/conversations/${conversation.id}/messages`, {
        content,
        messageType
      });

      if (response.data.success) {
        setMessages(prev => [...prev, response.data.data.message]);
        scrollToBottom();
      }
    } catch (error) {
      console.error('Error enviando mensaje:', error);
    } finally {
      setSending(false);
    }
  };

  const handleStatusChange = (newStatus: string) => {
    changeConversationStatus(conversation.id, newStatus);
    onConversationUpdate({ ...conversation, status: newStatus });
  };

  const handleAssign = (assignedTo: string | null) => {
    assignConversation(conversation.id, assignedTo);
  };

  const handleTyping = () => {
    startTyping(conversation.id);
  };

  useEffect(() => {
    loadMessages();
  }, [conversation.id]);

  useEffect(() => {
    scrollToBottom();
  }, [messages]);

  return (
    <div className="h-full flex flex-col bg-white">
      {/* Chat Header */}
      <ChatHeader
        conversation={conversation}
        onStatusChange={handleStatusChange}
        onAssign={handleAssign}
        onToggleContactInfo={onToggleContactInfo}
        showContactInfo={showContactInfo}
      />

      {/* Messages */}
      <div className="flex-1 overflow-y-auto p-4 space-y-4">
        {loading ? (
          <div className="flex items-center justify-center h-full">
            <div className="text-center">
              <div className="animate-spin rounded-full h-8 w-8 border-b-2 border-indigo-600 mx-auto"></div>
              <p className="mt-2 text-gray-600">Cargando mensajes...</p>
            </div>
          </div>
        ) : (
          <>
            <MessageList messages={messages} />

            {/* Typing indicator */}
            {typingUsers.size > 0 && (
              <div className="flex items-center space-x-2 text-gray-500 text-sm">
                <div className="flex space-x-1">
                  <div className="w-2 h-2 bg-gray-400 rounded-full animate-bounce"></div>
                  <div className="w-2 h-2 bg-gray-400 rounded-full animate-bounce" style={{ animationDelay: '0.1s' }}></div>
                  <div className="w-2 h-2 bg-gray-400 rounded-full animate-bounce" style={{ animationDelay: '0.2s' }}></div>
                </div>
                <span>Escribiendo...</span>
              </div>
            )}

            <div ref={messagesEndRef} />
          </>
        )}
      </div>

      {/* Message Input */}
      <MessageInput
        onSendMessage={sendMessage}
        onTyping={handleTyping}
        disabled={sending || conversation.whatsappAccount.status !== 'ACTIVE'}
        placeholder={
          conversation.whatsappAccount.status !== 'ACTIVE'
            ? 'Cuenta WhatsApp desconectada'
            : 'Escribe un mensaje...'
        }
      />
    </div>
  );
};

export default ChatInterface;
