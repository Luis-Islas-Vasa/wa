import { useEffect, useRef, useCallback } from 'react';
import { io, Socket } from 'socket.io-client';
import { useAuth } from '../contexts/AuthContext';
import toast from 'react-hot-toast';

interface UseSocketOptions {
  onNewMessage?: (data: any) => void;
  onConversationUpdate?: (data: any) => void;
  onMessageStatusUpdate?: (data: any) => void;
  onUserTyping?: (data: any) => void;
  onConversationAssigned?: (data: any) => void;
}

export const useSocket = (options: UseSocketOptions = {}) => {
  const { state } = useAuth();
  const socketRef = useRef<Socket | null>(null);

  const {
    onNewMessage,
    onConversationUpdate,
    onMessageStatusUpdate,
    onUserTyping,
    onConversationAssigned
  } = options;

  // Conectar socket
  const connect = useCallback(() => {
    if (!state.isAuthenticated || !state.accessToken || socketRef.current) {
      return;
    }

    const socket = io(process.env.REACT_APP_WS_URL || 'ws://localhost:3000', {
      auth: {
        token: state.accessToken
      },
      transports: ['websocket']
    });

    socketRef.current = socket;

    // Event listeners
    socket.on('connect', () => {
      console.log('Socket conectado');
    });

    socket.on('disconnect', () => {
      console.log('Socket desconectado');
    });

    socket.on('connected', (data) => {
      console.log('Usuario autenticado en socket:', data);
    });

    socket.on('error', (error) => {
      console.error('Error en socket:', error);
      toast.error(error.message || 'Error de conexión');
    });

    // Eventos de negocio
    socket.on('new-message', (data) => {
      console.log('Nuevo mensaje recibido:', data);
      onNewMessage?.(data);

      // Mostrar notificación si no es del usuario actual
      if (data.message.direction === 'INBOUND') {
        toast.success(`Nuevo mensaje de ${data.message.conversation?.customerName || 'Cliente'}`);
      }
    });

    socket.on('conversation-updated', (data) => {
      console.log('Conversación actualizada:', data);
      onConversationUpdate?.(data);
    });

    socket.on('message-status-update', (data) => {
      console.log('Estado de mensaje actualizado:', data);
      onMessageStatusUpdate?.(data);
    });

    socket.on('user-typing', (data) => {
      onUserTyping?.(data);
    });

    socket.on('conversation-assigned', (data) => {
      console.log('Conversación asignada:', data);
      onConversationAssigned?.(data);

      // Mostrar notificación
      if (data.assignedTo === state.user?.id) {
        toast.success('Se te ha asignado una nueva conversación');
      }
    });

    return socket;
  }, [
    state.isAuthenticated,
    state.accessToken,
    state.user?.id,
    onNewMessage,
    onConversationUpdate,
    onMessageStatusUpdate,
    onUserTyping,
    onConversationAssigned
  ]);

  // Desconectar socket
  const disconnect = useCallback(() => {
    if (socketRef.current) {
      socketRef.current.disconnect();
      socketRef.current = null;
    }
  }, []);

  // Funciones para emitir eventos
  const joinConversations = useCallback((conversationIds: string[]) => {
    if (socketRef.current) {
      socketRef.current.emit('join-conversations', conversationIds);
    }
  }, []);

  const startTyping = useCallback((conversationId: string) => {
    if (socketRef.current) {
      socketRef.current.emit('typing-start', { conversationId });
    }
  }, []);

  const stopTyping = useCallback((conversationId: string) => {
    if (socketRef.current) {
      socketRef.current.emit('typing-stop', { conversationId });
    }
  }, []);

  const changeConversationStatus = useCallback((conversationId: string, status: string) => {
    if (socketRef.current) {
      socketRef.current.emit('conversation-status-change', { conversationId, status });
    }
  }, []);

  const assignConversation = useCallback((conversationId: string, assignedTo: string | null) => {
    if (socketRef.current) {
      socketRef.current.emit('assign-conversation', { conversationId, assignedTo });
    }
  }, []);

  // Efectos
  useEffect(() => {
    if (state.isAuthenticated) {
      connect();
    } else {
      disconnect();
    }

    return () => {
      disconnect();
    };
  }, [state.isAuthenticated, connect, disconnect]);

  return {
    socket: socketRef.current,
    isConnected: socketRef.current?.connected || false,
    joinConversations,
    startTyping,
    stopTyping,
    changeConversationStatus,
    assignConversation
  };
};
