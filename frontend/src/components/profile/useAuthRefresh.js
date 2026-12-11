import { useEffect } from 'react';
import axios from 'axios';
import { toast } from 'react-toastify';
import { API, clearTokens } from './api';

/** Rafraîchit le token sur une réponse 401 et redirige vers /login si impossible. */
export default function useAuthRefresh(navigate) {
  useEffect(() => {
    const refreshToken = async () => {
      try {
        const refresh = localStorage.getItem('refresh_token');
        if (!refresh) {
          toast.error('Session expirée, veuillez vous reconnecter');
          navigate('/login');
          return null;
        }
        const response = await axios.post(`${API}/users/refresh-token/`, { refresh });
        localStorage.setItem('access_token', response.data.access);
        return response.data.access;
      } catch (error) {
        console.error('Erreur rafraîchissement token:', error);
        clearTokens();
        navigate('/login');
        return null;
      }
    };

    const interceptor = axios.interceptors.response.use(
      (response) => response,
      async (error) => {
        const originalRequest = error.config;
        if (error.response?.status === 401 && !originalRequest._retry) {
          originalRequest._retry = true;
          const newToken = await refreshToken();
          if (newToken) {
            axios.defaults.headers.common['Authorization'] = `Bearer ${newToken}`;
            originalRequest.headers['Authorization'] = `Bearer ${newToken}`;
            return axios(originalRequest);
          }
        }
        if (error.response?.status === 401) {
          toast.error('Session expirée, veuillez vous reconnecter');
          clearTokens();
          navigate('/login');
        }
        return Promise.reject(error);
      },
    );

    return () => axios.interceptors.response.eject(interceptor);
  }, [navigate]);
}
