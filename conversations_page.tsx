import React, { useState, useEffect } from 'react';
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
