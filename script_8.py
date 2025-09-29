# PASO 8: INTERFAZ DE CHAT COMPLETA
print("💬 CREANDO INTERFAZ DE CHAT COMPLETA")
print("=" * 50)

# 21. Página de Conversaciones
conversations_page = '''import React, { useState, useEffect } from 'react';
import { useSearchParams } from 'react-router-dom';
import ConversationsList from '../components/chat/ConversationsList';
import ChatInterface from '../components/chat/ChatInterface';
import ContactInfo from '../components/chat/ContactInfo';
import { useSocket } from '../hooks/useSocket';
import axios from 'axios';

interface Conversation {
  id: string;
  customerName: string;
  customerPhone: string;
  status: string;
  lastMessage: string;
  lastMessageAt: string;
  unreadCount: number;
  assignedUser?: {
    id: string;
    name: string;
  };
  whatsappAccount: {
    businessName: string;
  };
}

const ConversationsPage: React.FC = () => {
  const [conversations, setConversations] = useState<Conversation[]>([]);
  const [selectedConversation, setSelectedConversation] = useState<Conversation | null>(null);
  const [loading, setLoading] = useState(true);
  const [showContactInfo, setShowContactInfo] = useState(false);
  const [searchParams, setSearchParams] = useSearchParams();

  const selectedId = searchParams.get('id');

  // Socket para actualizaciones en tiempo real
  const { joinConversations } = useSocket({
    onNewMessage: (data) => {
      // Actualizar lista de conversaciones
      setConversations(prev => 
        prev.map(conv => 
          conv.id === data.conversationId 
            ? { 
                ...conv, 
                lastMessage: data.message.content?.text || 'Archivo adjunto',
                lastMessageAt: data.message.timestamp,
                unreadCount: conv.id === selectedConversation?.id ? 0 : conv.unreadCount + 1
              }
            : conv
        )
      );
    },
    onConversationUpdate: (data) => {
      setConversations(prev => 
        prev.map(conv => 
          conv.id === data.conversationId 
            ? { ...conv, ...data }
            : conv
        )
      );
    },
    onConversationAssigned: (data) => {
      setConversations(prev => 
        prev.map(conv => 
          conv.id === data.conversationId 
            ? { ...conv, assignedUser: data.assignedUser }
            : conv
        )
      );
    }
  });

  // Cargar conversaciones
  const loadConversations = async () => {
    try {
      setLoading(true);
      const response = await axios.get('/api/conversations');
      
      if (response.data.success) {
        setConversations(response.data.data.conversations);
        
        // Unirse a las conversaciones en Socket.io
        const conversationIds = response.data.data.conversations.map((c: any) => c.id);
        joinConversations(conversationIds);

        // Seleccionar conversación si hay ID en URL
        if (selectedId) {
          const conversation = response.data.data.conversations.find((c: any) => c.id === selectedId);
          if (conversation) {
            setSelectedConversation(conversation);
          }
        }
      }
    } catch (error) {
      console.error('Error cargando conversaciones:', error);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadConversations();
  }, []);

  const handleConversationSelect = (conversation: Conversation) => {
    setSelectedConversation(conversation);
    setSearchParams({ id: conversation.id });
    setShowContactInfo(false);
  };

  const handleConversationUpdate = (updatedConversation: Conversation) => {
    setConversations(prev => 
      prev.map(conv => 
        conv.id === updatedConversation.id ? updatedConversation : conv
      )
    );
    
    if (selectedConversation?.id === updatedConversation.id) {
      setSelectedConversation(updatedConversation);
    }
  };

  if (loading) {
    return (
      <div className="h-full flex items-center justify-center">
        <div className="text-center">
          <div className="animate-spin rounded-full h-8 w-8 border-b-2 border-indigo-600 mx-auto"></div>
          <p className="mt-2 text-gray-600">Cargando conversaciones...</p>
        </div>
      </div>
    );
  }

  return (
    <div className="h-full flex">
      {/* Lista de conversaciones */}
      <div className="w-1/3 border-r border-gray-200 bg-white">
        <ConversationsList
          conversations={conversations}
          selectedConversation={selectedConversation}
          onConversationSelect={handleConversationSelect}
          onConversationUpdate={handleConversationUpdate}
        />
      </div>

      {/* Chat interface */}
      <div className="flex-1 flex">
        {selectedConversation ? (
          <>
            <div className={`${showContactInfo ? 'w-2/3' : 'w-full'} transition-all duration-300`}>
              <ChatInterface
                conversation={selectedConversation}
                onConversationUpdate={handleConversationUpdate}
                onToggleContactInfo={() => setShowContactInfo(!showContactInfo)}
                showContactInfo={showContactInfo}
              />
            </div>
            
            {showContactInfo && (
              <div className="w-1/3 border-l border-gray-200">
                <ContactInfo
                  conversation={selectedConversation}
                  onClose={() => setShowContactInfo(false)}
                />
              </div>
            )}
          </>
        ) : (
          <div className="w-full flex items-center justify-center bg-gray-50">
            <div className="text-center">
              <svg className="mx-auto h-12 w-12 text-gray-400" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M8 12h.01M12 12h.01M16 12h.01M21 12c0 4.418-4.03 8-9 8a9.863 9.863 0 01-4.255-.949L3 20l1.395-3.72C3.512 15.042 3 13.574 3 12c0-4.418 4.03-8 9-8s9 3.582 9 8z" />
              </svg>
              <h3 className="mt-4 text-lg font-medium text-gray-900">
                Selecciona una conversación
              </h3>
              <p className="mt-2 text-sm text-gray-500">
                Elige una conversación de la lista para comenzar a chatear
              </p>
            </div>
          </div>
        )}
      </div>
    </div>
  );
};

export default ConversationsPage;
'''

# 22. Lista de Conversaciones
conversations_list = '''import React, { useState } from 'react';
import { formatDistanceToNow } from 'date-fns';
import { es } from 'date-fns/locale';

interface Conversation {
  id: string;
  customerName: string;
  customerPhone: string;
  status: string;
  lastMessage: string;
  lastMessageAt: string;
  unreadCount: number;
  assignedUser?: {
    id: string;
    name: string;
  };
  whatsappAccount: {
    businessName: string;
  };
}

interface ConversationsListProps {
  conversations: Conversation[];
  selectedConversation: Conversation | null;
  onConversationSelect: (conversation: Conversation) => void;
  onConversationUpdate: (conversation: Conversation) => void;
}

const ConversationsList: React.FC<ConversationsListProps> = ({
  conversations,
  selectedConversation,
  onConversationSelect,
  onConversationUpdate
}) => {
  const [filter, setFilter] = useState('all');
  const [search, setSearch] = useState('');

  const statusColors = {
    OPEN: 'bg-green-100 text-green-800',
    PENDING: 'bg-yellow-100 text-yellow-800',
    ASSIGNED: 'bg-blue-100 text-blue-800',
    RESOLVED: 'bg-gray-100 text-gray-800'
  };

  const statusLabels = {
    OPEN: 'Abierta',
    PENDING: 'Pendiente',
    ASSIGNED: 'Asignada',
    RESOLVED: 'Resuelta'
  };

  const filteredConversations = conversations.filter(conv => {
    // Filtro por estado
    if (filter !== 'all' && conv.status !== filter) {
      return false;
    }

    // Filtro por búsqueda
    if (search) {
      const searchLower = search.toLowerCase();
      return (
        conv.customerName.toLowerCase().includes(searchLower) ||
        conv.customerPhone.includes(searchLower) ||
        conv.lastMessage.toLowerCase().includes(searchLower)
      );
    }

    return true;
  });

  const formatTime = (dateString: string) => {
    return formatDistanceToNow(new Date(dateString), {
      addSuffix: true,
      locale: es
    });
  };

  return (
    <div className="h-full flex flex-col">
      {/* Header */}
      <div className="p-4 border-b border-gray-200">
        <h2 className="text-lg font-semibold text-gray-900 mb-4">
          Conversaciones
        </h2>
        
        {/* Search */}
        <div className="relative mb-4">
          <div className="absolute inset-y-0 left-0 pl-3 flex items-center pointer-events-none">
            <svg className="h-5 w-5 text-gray-400" fill="none" stroke="currentColor" viewBox="0 0 24 24">
              <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M21 21l-6-6m2-5a7 7 0 11-14 0 7 7 0 0114 0z" />
            </svg>
          </div>
          <input
            type="text"
            className="block w-full pl-10 pr-3 py-2 border border-gray-300 rounded-md leading-5 bg-white placeholder-gray-500 focus:outline-none focus:placeholder-gray-400 focus:ring-1 focus:ring-indigo-500 focus:border-indigo-500 sm:text-sm"
            placeholder="Buscar conversaciones..."
            value={search}
            onChange={(e) => setSearch(e.target.value)}
          />
        </div>

        {/* Filters */}
        <div className="flex space-x-1">
          {[
            { value: 'all', label: 'Todas' },
            { value: 'OPEN', label: 'Abiertas' },
            { value: 'PENDING', label: 'Pendientes' },
            { value: 'ASSIGNED', label: 'Asignadas' }
          ].map(filterOption => (
            <button
              key={filterOption.value}
              onClick={() => setFilter(filterOption.value)}
              className={`px-3 py-1 text-xs font-medium rounded-full transition-colors ${
                filter === filterOption.value
                  ? 'bg-indigo-100 text-indigo-800'
                  : 'bg-gray-100 text-gray-600 hover:bg-gray-200'
              }`}
            >
              {filterOption.label}
            </button>
          ))}
        </div>
      </div>

      {/* Conversations list */}
      <div className="flex-1 overflow-y-auto">
        {filteredConversations.length === 0 ? (
          <div className="p-4 text-center text-gray-500">
            <p>No hay conversaciones que coincidan con los filtros</p>
          </div>
        ) : (
          filteredConversations.map(conversation => (
            <div
              key={conversation.id}
              onClick={() => onConversationSelect(conversation)}
              className={`p-4 border-b border-gray-100 cursor-pointer hover:bg-gray-50 transition-colors ${
                selectedConversation?.id === conversation.id ? 'bg-indigo-50 border-indigo-200' : ''
              }`}
            >
              <div className="flex items-start justify-between">
                <div className="flex-1 min-w-0">
                  {/* Customer name and phone */}
                  <div className="flex items-center space-x-2 mb-1">
                    <p className="text-sm font-medium text-gray-900 truncate">
                      {conversation.customerName || conversation.customerPhone}
                    </p>
                    {conversation.unreadCount > 0 && (
                      <span className="inline-flex items-center justify-center px-2 py-1 text-xs font-bold leading-none text-white bg-red-500 rounded-full">
                        {conversation.unreadCount}
                      </span>
                    )}
                  </div>

                  {/* Last message */}
                  <p className="text-sm text-gray-600 truncate mb-2">
                    {conversation.lastMessage}
                  </p>

                  {/* Status and account */}
                  <div className="flex items-center justify-between">
                    <div className="flex items-center space-x-2">
                      <span className={`inline-flex items-center px-2.5 py-0.5 rounded-full text-xs font-medium ${
                        statusColors[conversation.status as keyof typeof statusColors]
                      }`}>
                        {statusLabels[conversation.status as keyof typeof statusLabels]}
                      </span>
                      
                      {conversation.assignedUser && (
                        <span className="text-xs text-gray-500">
                          → {conversation.assignedUser.name}
                        </span>
                      )}
                    </div>
                  </div>

                  {/* WhatsApp account */}
                  <p className="text-xs text-gray-400 mt-1">
                    {conversation.whatsappAccount.businessName}
                  </p>
                </div>

                {/* Time */}
                <div className="ml-2 flex-shrink-0">
                  <p className="text-xs text-gray-500">
                    {formatTime(conversation.lastMessageAt)}
                  </p>
                </div>
              </div>
            </div>
          ))
        )}
      </div>
    </div>
  );
};

export default ConversationsList;
'''

# 23. Interface de Chat
chat_interface = '''import React, { useState, useEffect, useRef } from 'react';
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
'''

# Escribir archivos
with open("conversations_page.tsx", "w") as f:
    f.write(conversations_page)

with open("conversations_list.tsx", "w") as f:
    f.write(conversations_list)

with open("chat_interface.tsx", "w") as f:
    f.write(chat_interface)

print("✅ Página de Conversaciones creada")
print("✅ Lista de Conversaciones creada")
print("✅ Interface de Chat creada")
print("\nCaracterísticas implementadas:")
print("  - Vista de conversaciones estilo WhatsApp Web")
print("  - Filtros y búsqueda de conversaciones")
print("  - Estados de conversación con colores")
print("  - Contador de mensajes no leídos")
print("  - Interface de chat completa")
print("  - Indicador de escritura en tiempo real")
print("  - Scroll automático a nuevos mensajes")
print("  - Gestión de estados de mensajes")