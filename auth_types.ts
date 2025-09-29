export interface LoginDto {
  email: string;
  password: string;
  role?: string;
}

export interface ChangePasswordDto {
  currentPassword: string;
  newPassword: string;
}

export interface RefreshTokenDto {
  refreshToken: string;
}

export interface AuthResponse {
  success: boolean;
  data: {
    user: {
      id: string;
      email: string;
      name: string;
      role: string;
      tenantId: string | null;
      tenant?: any;
      permissions: string[];
    };
    accessToken: string;
    refreshToken: string;
  };
}

export interface UserPayload {
  userId: string;
  tenantId: string | null;
  email: string;
  role: string;
  permissions: string[];
}

export interface AuthRequest extends Request {
  user?: UserPayload;
}
