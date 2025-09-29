import React, { useState } from 'react';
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
