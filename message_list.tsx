import React from 'react';
import { formatDistanceToNow } from 'date-fns';
import { es } from 'date-fns/locale';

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

interface MessageListProps {
  messages: Message[];
}

const MessageList: React.FC<MessageListProps> = ({ messages }) => {
  const formatTime = (timestamp: string) => {
    const date = new Date(timestamp);
    return date.toLocaleTimeString('es-ES', { 
      hour: '2-digit', 
      minute: '2-digit' 
    });
  };

  const getMessageContent = (message: Message) => {
    switch (message.messageType) {
      case 'TEXT':
        return message.content?.text || 'Mensaje de texto';
      case 'IMAGE':
        return '📸 Imagen';
      case 'DOCUMENT':
        return '📄 Documento';
      case 'AUDIO':
        return '🎵 Audio';
      case 'VIDEO':
        return '🎥 Video';
      case 'TEMPLATE':
        return '📋 Mensaje de plantilla';
      default:
        return 'Mensaje multimedia';
    }
  };

  const getStatusIcon = (status: string) => {
    switch (status) {
      case 'SENT':
        return '✓';
      case 'DELIVERED':
        return '✓✓';
      case 'READ':
        return '✓✓';
      case 'FAILED':
        return '✗';
      default:
        return '';
    }
  };

  const getStatusColor = (status: string) => {
    switch (status) {
      case 'SENT':
        return 'text-gray-400';
      case 'DELIVERED':
        return 'text-gray-400';
      case 'READ':
        return 'text-blue-500';
      case 'FAILED':
        return 'text-red-500';
      default:
        return 'text-gray-400';
    }
  };

  return (
    <div className="space-y-4">
      {messages.map((message, index) => {
        const isOutbound = message.direction === 'OUTBOUND';
        const showDateSeparator = index === 0 || 
          new Date(message.timestamp).toDateString() !== new Date(messages[index - 1].timestamp).toDateString();

        return (
          <div key={message.id}>
            {/* Date separator */}
            {showDateSeparator && (
              <div className="flex justify-center my-4">
                <span className="bg-gray-200 text-gray-600 text-xs px-3 py-1 rounded-full">
                  {new Date(message.timestamp).toLocaleDateString('es-ES', {
                    weekday: 'long',
                    year: 'numeric',
                    month: 'long',
                    day: 'numeric'
                  })}
                </span>
              </div>
            )}

            {/* Message */}
            <div className={`flex ${isOutbound ? 'justify-end' : 'justify-start'}`}>
              <div className={`max-w-xs lg:max-w-md px-4 py-2 rounded-lg ${
                isOutbound 
                  ? 'bg-indigo-600 text-white' 
                  : 'bg-gray-200 text-gray-900'
              }`}>
                {/* Sender name for outbound messages */}
                {isOutbound && message.sentByUser && (
                  <p className="text-xs text-indigo-200 mb-1">
                    {message.sentByUser.name}
                  </p>
                )}

                {/* Message content */}
                <div className="break-words">
                  {message.messageType === 'TEXT' ? (
                    <p className="text-sm">{message.content?.text}</p>
                  ) : (
                    <div className="flex items-center space-x-2">
                      <span className="text-sm">{getMessageContent(message)}</span>
                      {message.messageType === 'IMAGE' && message.content?.mediaId && (
                        <div className="w-48 h-32 bg-gray-300 rounded-lg flex items-center justify-center">
                          <span className="text-gray-600">Vista previa no disponible</span>
                        </div>
                      )}
                    </div>
                  )}
                </div>

                {/* Timestamp and status */}
                <div className={`flex items-center justify-end mt-1 space-x-1 ${
                  isOutbound ? 'text-indigo-200' : 'text-gray-500'
                }`}>
                  <span className="text-xs">
                    {formatTime(message.timestamp)}
                  </span>
                  {isOutbound && (
                    <span className={`text-xs ${getStatusColor(message.status)}`}>
                      {getStatusIcon(message.status)}
                    </span>
                  )}
                </div>
              </div>
            </div>
          </div>
        );
      })}
    </div>
  );
};

export default MessageList;
