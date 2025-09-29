# PASO 6: FRONTEND REACT COMPLETO - PARTE 1
print("⚛️ CREANDO FRONTEND REACT COMPLETO")
print("=" * 50)

# 14. Context de Autenticación
auth_context = '''import React, { createContext, useContext, useReducer, useEffect } from 'react';
import axios from 'axios';
import toast from 'react-hot-toast';

interface User {
  id: string;
  email: string;
  name: string;
  role: string;
  tenantId: string | null;
  tenant?: any;
  permissions: string[];
}

interface AuthState {
  user: User | null;
  accessToken: string | null;
  refreshToken: string | null;
  isAuthenticated: boolean;
  isLoading: boolean;
}

type AuthAction =
  | { type: 'LOGIN_START' }
  | { type: 'LOGIN_SUCCESS'; payload: { user: User; accessToken: string; refreshToken: string } }
  | { type: 'LOGIN_FAILURE' }
  | { type: 'LOGOUT' }
  | { type: 'TOKEN_REFRESH'; payload: { accessToken: string } }
  | { type: 'SET_LOADING'; payload: boolean };

const initialState: AuthState = {
  user: null,
  accessToken: localStorage.getItem('accessToken'),
  refreshToken: localStorage.getItem('refreshToken'),
  isAuthenticated: false,
  isLoading: true
};

const authReducer = (state: AuthState, action: AuthAction): AuthState => {
  switch (action.type) {
    case 'LOGIN_START':
      return { ...state, isLoading: true };
    
    case 'LOGIN_SUCCESS':
      localStorage.setItem('accessToken', action.payload.accessToken);
      localStorage.setItem('refreshToken', action.payload.refreshToken);
      return {
        ...state,
        user: action.payload.user,
        accessToken: action.payload.accessToken,
        refreshToken: action.payload.refreshToken,
        isAuthenticated: true,
        isLoading: false
      };
    
    case 'LOGIN_FAILURE':
      localStorage.removeItem('accessToken');
      localStorage.removeItem('refreshToken');
      return {
        ...state,
        user: null,
        accessToken: null,
        refreshToken: null,
        isAuthenticated: false,
        isLoading: false
      };
    
    case 'LOGOUT':
      localStorage.removeItem('accessToken');
      localStorage.removeItem('refreshToken');
      return {
        ...state,
        user: null,
        accessToken: null,
        refreshToken: null,
        isAuthenticated: false,
        isLoading: false
      };
    
    case 'TOKEN_REFRESH':
      localStorage.setItem('accessToken', action.payload.accessToken);
      return {
        ...state,
        accessToken: action.payload.accessToken
      };
    
    case 'SET_LOADING':
      return { ...state, isLoading: action.payload };
    
    default:
      return state;
  }
};

interface AuthContextType {
  state: AuthState;
  login: (email: string, password: string, role?: string) => Promise<void>;
  logout: () => void;
  refreshToken: () => Promise<void>;
  hasPermission: (permission: string) => boolean;
  hasRole: (roles: string[]) => boolean;
}

const AuthContext = createContext<AuthContextType | undefined>(undefined);

export const useAuth = () => {
  const context = useContext(AuthContext);
  if (context === undefined) {
    throw new Error('useAuth must be used within an AuthProvider');
  }
  return context;
};

// Configurar axios interceptors
const setupAxiosInterceptors = (refreshTokenFn: () => Promise<void>) => {
  // Request interceptor para agregar token
  axios.interceptors.request.use(
    (config) => {
      const token = localStorage.getItem('accessToken');
      if (token) {
        config.headers.Authorization = `Bearer ${token}`;
      }
      return config;
    },
    (error) => Promise.reject(error)
  );

  // Response interceptor para manejar token expirado
  axios.interceptors.response.use(
    (response) => response,
    async (error) => {
      const originalRequest = error.config;

      if (error.response?.status === 401 && !originalRequest._retry) {
        originalRequest._retry = true;

        try {
          await refreshTokenFn();
          const token = localStorage.getItem('accessToken');
          originalRequest.headers.Authorization = `Bearer ${token}`;
          return axios(originalRequest);
        } catch (refreshError) {
          // Si el refresh falla, hacer logout
          window.location.href = '/login';
          return Promise.reject(refreshError);
        }
      }

      return Promise.reject(error);
    }
  );
};

export const AuthProvider: React.FC<{ children: React.ReactNode }> = ({ children }) => {
  const [state, dispatch] = useReducer(authReducer, initialState);

  const login = async (email: string, password: string, role?: string) => {
    try {
      dispatch({ type: 'LOGIN_START' });

      const response = await axios.post('/api/auth/login', {
        email,
        password,
        role
      });

      if (response.data.success) {
        dispatch({
          type: 'LOGIN_SUCCESS',
          payload: response.data.data
        });
        toast.success('Login exitoso');
      } else {
        throw new Error(response.data.message);
      }
    } catch (error: any) {
      dispatch({ type: 'LOGIN_FAILURE' });
      toast.error(error.response?.data?.message || 'Error en el login');
      throw error;
    }
  };

  const logout = () => {
    dispatch({ type: 'LOGOUT' });
    toast.success('Sesión cerrada');
  };

  const refreshToken = async () => {
    try {
      const refreshToken = localStorage.getItem('refreshToken');
      if (!refreshToken) {
        throw new Error('No refresh token available');
      }

      const response = await axios.post('/api/auth/refresh', {
        refreshToken
      });

      if (response.data.success) {
        dispatch({
          type: 'TOKEN_REFRESH',
          payload: { accessToken: response.data.data.accessToken }
        });
      }
    } catch (error) {
      dispatch({ type: 'LOGOUT' });
      throw error;
    }
  };

  const hasPermission = (permission: string): boolean => {
    if (!state.user) return false;
    if (state.user.role === 'SUPER_ADMIN') return true;
    return state.user.permissions.includes(permission) || state.user.permissions.includes('all');
  };

  const hasRole = (roles: string[]): boolean => {
    if (!state.user) return false;
    return roles.includes(state.user.role);
  };

  // Verificar autenticación al cargar la aplicación
  useEffect(() => {
    const checkAuth = async () => {
      try {
        const token = localStorage.getItem('accessToken');
        if (!token) {
          dispatch({ type: 'SET_LOADING', payload: false });
          return;
        }

        const response = await axios.get('/api/auth/me');
        if (response.data.success) {
          dispatch({
            type: 'LOGIN_SUCCESS',
            payload: {
              user: response.data.data.user,
              accessToken: token,
              refreshToken: localStorage.getItem('refreshToken') || ''
            }
          });
        } else {
          dispatch({ type: 'LOGIN_FAILURE' });
        }
      } catch (error) {
        dispatch({ type: 'LOGIN_FAILURE' });
      }
    };

    checkAuth();
  }, []);

  // Configurar interceptors de axios
  useEffect(() => {
    setupAxiosInterceptors(refreshToken);
  }, []);

  const value: AuthContextType = {
    state,
    login,
    logout,
    refreshToken,
    hasPermission,
    hasRole
  };

  return (
    <AuthContext.Provider value={value}>
      {children}
    </AuthContext.Provider>
  );
};
'''

# 15. Hook para Socket.io
socket_hook = '''import { useEffect, useRef, useCallback } from 'react';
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
'''

# 16. Componente de Login
login_component = '''import React, { useState } from 'react';
import { useNavigate, useLocation } from 'react-router-dom';
import { useAuth } from '../contexts/AuthContext';
import toast from 'react-hot-toast';

const LoginPage: React.FC = () => {
  const [formData, setFormData] = useState({
    email: '',
    password: '',
    role: ''
  });
  const [isLoading, setIsLoading] = useState(false);
  
  const { login } = useAuth();
  const navigate = useNavigate();
  const location = useLocation();

  const from = location.state?.from?.pathname || '/';

  const demoAccounts = [
    {
      role: 'SUPER_ADMIN',
      email: 'admin@miagencia.com',
      password: 'admin123',
      label: 'Super Administrador',
      description: 'Acceso completo al sistema'
    },
    {
      role: 'ADMIN',
      email: 'gerente@doncarlos.com',
      password: 'gerente123',
      label: 'Admin Cliente',
      description: 'Gestión de equipo y cuentas'
    },
    {
      role: 'AGENT',
      email: 'atencion@doncarlos.com',
      password: 'agente123',
      label: 'Agente',
      description: 'Gestión de conversaciones'
    }
  ];

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    
    if (!formData.email || !formData.password) {
      toast.error('Por favor completa todos los campos');
      return;
    }

    setIsLoading(true);
    
    try {
      await login(formData.email, formData.password, formData.role);
      navigate(from, { replace: true });
    } catch (error) {
      // Error ya mostrado en el context
    } finally {
      setIsLoading(false);
    }
  };

  const handleDemoLogin = (account: typeof demoAccounts[0]) => {
    setFormData({
      email: account.email,
      password: account.password,
      role: account.role
    });
  };

  const handleChange = (e: React.ChangeEvent<HTMLInputElement | HTMLSelectElement>) => {
    setFormData(prev => ({
      ...prev,
      [e.target.name]: e.target.value
    }));
  };

  return (
    <div className="min-h-screen bg-gradient-to-br from-blue-50 to-indigo-100 flex items-center justify-center py-12 px-4 sm:px-6 lg:px-8">
      <div className="max-w-md w-full space-y-8">
        {/* Header */}
        <div className="text-center">
          <div className="mx-auto h-12 w-12 bg-indigo-600 rounded-lg flex items-center justify-center">
            <svg className="w-8 h-8 text-white" fill="none" stroke="currentColor" viewBox="0 0 24 24">
              <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M8 12h.01M12 12h.01M16 12h.01M21 12c0 4.418-4.03 8-9 8a9.863 9.863 0 01-4.255-.949L3 20l1.395-3.72C3.512 15.042 3 13.574 3 12c0-4.418 4.03-8 9-8s9 3.582 9 8z" />
            </svg>
          </div>
          <h2 className="mt-6 text-3xl font-extrabold text-gray-900">
            WhatsApp CRM
          </h2>
          <p className="mt-2 text-sm text-gray-600">
            Gestión Multi-Tenant para Agencias de Marketing
          </p>
        </div>

        {/* Form */}
        <form className="mt-8 space-y-6" onSubmit={handleSubmit}>
          <div className="space-y-4">
            {/* Role Selection */}
            <div>
              <label htmlFor="role" className="block text-sm font-medium text-gray-700">
                Tipo de Usuario
              </label>
              <select
                id="role"
                name="role"
                value={formData.role}
                onChange={handleChange}
                className="mt-1 relative block w-full px-3 py-2 border border-gray-300 placeholder-gray-500 text-gray-900 rounded-lg focus:outline-none focus:ring-indigo-500 focus:border-indigo-500 focus:z-10 sm:text-sm"
              >
                <option value="">Selecciona tu rol</option>
                <option value="SUPER_ADMIN">Super Administrador</option>
                <option value="ADMIN">Administrador Cliente</option>
                <option value="AGENT">Agente</option>
              </select>
            </div>

            {/* Email */}
            <div>
              <label htmlFor="email" className="block text-sm font-medium text-gray-700">
                Email
              </label>
              <input
                id="email"
                name="email"
                type="email"
                value={formData.email}
                onChange={handleChange}
                className="mt-1 relative block w-full px-3 py-2 border border-gray-300 placeholder-gray-500 text-gray-900 rounded-lg focus:outline-none focus:ring-indigo-500 focus:border-indigo-500 focus:z-10 sm:text-sm"
                placeholder="tu@email.com"
              />
            </div>

            {/* Password */}
            <div>
              <label htmlFor="password" className="block text-sm font-medium text-gray-700">
                Contraseña
              </label>
              <input
                id="password"
                name="password"
                type="password"
                value={formData.password}
                onChange={handleChange}
                className="mt-1 relative block w-full px-3 py-2 border border-gray-300 placeholder-gray-500 text-gray-900 rounded-lg focus:outline-none focus:ring-indigo-500 focus:border-indigo-500 focus:z-10 sm:text-sm"
                placeholder="••••••••"
              />
            </div>
          </div>

          {/* Submit Button */}
          <div>
            <button
              type="submit"
              disabled={isLoading}
              className="group relative w-full flex justify-center py-2 px-4 border border-transparent text-sm font-medium rounded-lg text-white bg-indigo-600 hover:bg-indigo-700 focus:outline-none focus:ring-2 focus:ring-offset-2 focus:ring-indigo-500 disabled:opacity-50 disabled:cursor-not-allowed"
            >
              {isLoading ? (
                <svg className="animate-spin -ml-1 mr-3 h-5 w-5 text-white" xmlns="http://www.w3.org/2000/svg" fill="none" viewBox="0 0 24 24">
                  <circle className="opacity-25" cx="12" cy="12" r="10" stroke="currentColor" strokeWidth="4"></circle>
                  <path className="opacity-75" fill="currentColor" d="M4 12a8 8 0 018-8V0C5.373 0 0 5.373 0 12h4zm2 5.291A7.962 7.962 0 014 12H0c0 3.042 1.135 5.824 3 7.938l3-2.647z"></path>
                </svg>
              ) : null}
              {isLoading ? 'Iniciando sesión...' : 'Iniciar Sesión'}
            </button>
          </div>
        </form>

        {/* Demo Accounts */}
        <div className="mt-6">
          <div className="relative">
            <div className="absolute inset-0 flex items-center">
              <div className="w-full border-t border-gray-300" />
            </div>
            <div className="relative flex justify-center text-sm">
              <span className="px-2 bg-gray-50 text-gray-500">Cuentas de Demostración</span>
            </div>
          </div>

          <div className="mt-6 space-y-3">
            {demoAccounts.map((account) => (
              <button
                key={account.role}
                onClick={() => handleDemoLogin(account)}
                className="w-full flex items-center px-4 py-3 border border-gray-300 rounded-lg hover:bg-gray-50 focus:outline-none focus:ring-2 focus:ring-indigo-500 transition-colors"
              >
                <div className="flex-1 text-left">
                  <div className="text-sm font-medium text-gray-900">{account.label}</div>
                  <div className="text-xs text-gray-500">{account.description}</div>
                </div>
                <div className="text-xs text-gray-400">{account.email}</div>
              </button>
            ))}
          </div>
        </div>
      </div>
    </div>
  );
};

export default LoginPage;
'''

# Escribir archivos
with open("auth_context.tsx", "w") as f:
    f.write(auth_context)

with open("socket_hook.ts", "w") as f:
    f.write(socket_hook)

with open("login_component.tsx", "w") as f:
    f.write(login_component)

print("✅ Context de Autenticación creado")
print("✅ Hook de Socket.io creado")
print("✅ Componente de Login creado")
print("\nCaracterísticas implementadas:")
print("  - Context de autenticación con reducers")
print("  - Interceptors de Axios para tokens")
print("  - Refresh token automático")
print("  - Verificación de permisos y roles")
print("  - Socket.io con autenticación JWT")
print("  - Eventos en tiempo real")
print("  - Login form con validación")
print("  - Cuentas demo para testing")