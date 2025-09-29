import React, { useState } from 'react';
import { useAuth } from '../../contexts/AuthContext';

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

interface ChatHeaderProps {
  conversation: Conversation;
  onStatusChange: (status: string) => void;
  onAssign: (assignedTo: string | null) => void;
  onToggleContactInfo: () => void;
  showContactInfo: boolean;
}

const ChatHeader: React.FC<ChatHeaderProps> = ({
  conversation,
  onStatusChange,
  onAssign,
  onToggleContactInfo,
  showContactInfo
}) => {
  const { hasRole, hasPermission, state } = useAuth();
  const [showStatusMenu, setShowStatusMenu] = useState(false);

  const statusOptions = [
    { value: 'OPEN', label: 'Abierta', color: 'text-green-600' },
    { value: 'PENDING', label: 'Pendiente', color: 'text-yellow-600' },
    { value: 'ASSIGNED', label: 'Asignada', color: 'text-blue-600' },
    { value: 'RESOLVED', label: 'Resuelta', color: 'text-gray-600' }
  ];

  const getCurrentStatusLabel = () => {
    const status = statusOptions.find(s => s.value === conversation.status);
    return status ? status.label : conversation.status;
  };

  const getCurrentStatusColor = () => {
    const status = statusOptions.find(s => s.value === conversation.status);
    return status ? status.color : 'text-gray-600';
  };

  const canChangeStatus = hasPermission('manage_conversations');
  const canAssign = hasRole(['ADMIN', 'SUPER_ADMIN']);

  return (
    <div className="border-b border-gray-200 bg-white px-6 py-4">
      <div className="flex items-center justify-between">
        {/* Customer info */}
        <div className="flex items-center space-x-4">
          <div className="flex-shrink-0">
            <div className="h-10 w-10 bg-indigo-600 rounded-full flex items-center justify-center">
              <span className="text-sm font-medium text-white">
                {(conversation.customerName || conversation.customerPhone).charAt(0).toUpperCase()}
              </span>
            </div>
          </div>

          <div>
            <h3 className="text-lg font-medium text-gray-900">
              {conversation.customerName || conversation.customerPhone}
            </h3>
            <div className="flex items-center space-x-2 text-sm text-gray-500">
              <span>{conversation.customerPhone}</span>
              <span>•</span>
              <span>{conversation.whatsappAccount.businessName}</span>
              {conversation.whatsappAccount.status !== 'ACTIVE' && (
                <>
                  <span>•</span>
                  <span className="text-red-500">Desconectado</span>
                </>
              )}
            </div>
          </div>
        </div>

        {/* Actions */}
        <div className="flex items-center space-x-4">
          {/* Status */}
          <div className="relative">
            <button
              onClick={() => canChangeStatus && setShowStatusMenu(!showStatusMenu)}
              disabled={!canChangeStatus}
              className={`flex items-center space-x-2 px-3 py-1 rounded-lg text-sm font-medium ${
                canChangeStatus 
                  ? 'hover:bg-gray-100 cursor-pointer' 
                  : 'cursor-default'
              } ${getCurrentStatusColor()}`}
            >
              <div className={`h-2 w-2 rounded-full ${
                conversation.status === 'OPEN' ? 'bg-green-400' :
                conversation.status === 'PENDING' ? 'bg-yellow-400' :
                conversation.status === 'ASSIGNED' ? 'bg-blue-400' :
                'bg-gray-400'
              }`} />
              <span>{getCurrentStatusLabel()}</span>
              {canChangeStatus && (
                <svg className="w-4 h-4" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                  <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M19 9l-7 7-7-7" />
                </svg>
              )}
            </button>

            {/* Status dropdown */}
            {showStatusMenu && canChangeStatus && (
              <div className="absolute right-0 mt-1 w-48 bg-white border border-gray-200 rounded-lg shadow-lg z-10">
                {statusOptions.map(status => (
                  <button
                    key={status.value}
                    onClick={() => {
                      onStatusChange(status.value);
                      setShowStatusMenu(false);
                    }}
                    className={`w-full text-left px-4 py-2 text-sm hover:bg-gray-100 flex items-center space-x-2 ${status.color}`}
                  >
                    <div className={`h-2 w-2 rounded-full ${
                      status.value === 'OPEN' ? 'bg-green-400' :
                      status.value === 'PENDING' ? 'bg-yellow-400' :
                      status.value === 'ASSIGNED' ? 'bg-blue-400' :
                      'bg-gray-400'
                    }`} />
                    <span>{status.label}</span>
                  </button>
                ))}
              </div>
            )}
          </div>

          {/* Assigned user */}
          {conversation.assignedUser && (
            <div className="flex items-center space-x-2 text-sm text-gray-600">
              <svg className="w-4 h-4" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M16 7a4 4 0 11-8 0 4 4 0 018 0zM12 14a7 7 0 00-7 7h14a7 7 0 00-7-7z" />
              </svg>
              <span>→ {conversation.assignedUser.name}</span>
            </div>
          )}

          {/* Contact info toggle */}
          <button
            onClick={onToggleContactInfo}
            className={`p-2 rounded-lg transition-colors ${
              showContactInfo 
                ? 'bg-indigo-100 text-indigo-600' 
                : 'text-gray-400 hover:text-gray-600 hover:bg-gray-100'
            }`}
            title="Información del contacto"
          >
            <svg className="w-5 h-5" fill="none" stroke="currentColor" viewBox="0 0 24 24">
              <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M13 16h-1v-4h-1m1-4h.01M21 12a9 9 0 11-18 0 9 9 0 0118 0z" />
            </svg>
          </button>

          {/* More actions */}
          <button className="p-2 text-gray-400 hover:text-gray-600 hover:bg-gray-100 rounded-lg transition-colors">
            <svg className="w-5 h-5" fill="none" stroke="currentColor" viewBox="0 0 24 24">
              <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M12 5v.01M12 12v.01M12 19v.01M12 6a1 1 0 110-2 1 1 0 010 2zm0 7a1 1 0 110-2 1 1 0 010 2zm0 7a1 1 0 110-2 1 1 0 010 2z" />
            </svg>
          </button>
        </div>
      </div>
    </div>
  );
};

export default ChatHeader;
