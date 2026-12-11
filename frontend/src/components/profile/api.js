import { API_BASE_URL } from '../../config/api';

export const API = `${API_BASE_URL}/api`;
export const DEFAULT_AVATAR = 'https://i.pravatar.cc/300';

export const authHeaders = (extra = {}) => ({
  Authorization: `Bearer ${localStorage.getItem('access_token')}`,
  ...extra,
});

// Les avatars sont renvoyés en chemin relatif (/media/...) par l'API.
export const mediaUrl = (path, fallback = DEFAULT_AVATAR) => (path ? `${API_BASE_URL}${path}` : fallback);

export const clearTokens = () => {
  localStorage.removeItem('access_token');
  localStorage.removeItem('refresh_token');
};
