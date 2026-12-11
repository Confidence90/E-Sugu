import { useEffect, useState } from 'react';
import axios from 'axios';
import { toast } from 'react-toastify';
import { API, authHeaders } from './api';

const toFormData = (data) => ({
  full_name: `${data.first_name || ''} ${data.last_name || ''}`.trim(),
  first_name: data.first_name || '',
  last_name: data.last_name || '',
  avatar: data.avatar || '',
  email: data.email || '',
  phone: data.phone || '',
  country_code: data.country_code || '+223',
  location: data.location || '',
});

/** Profil de l'utilisateur connecté, ses commandes et la mise à jour du profil. */
export default function useProfile(navigate) {
  const [user, setUser] = useState(null);
  const [orders, setOrders] = useState([]);
  const [formData, setFormData] = useState({
    full_name: '',
    first_name: '',
    last_name: '',
    avatar: '',
    email: '',
    phone: '',
  });
  const [isLoading, setIsLoading] = useState(false);

  const fetchProfile = async () => {
    setIsLoading(true);
    try {
      if (!localStorage.getItem('access_token')) {
        toast.error('Veuillez vous connecter');
        navigate('/login');
        return;
      }
      const res = await axios.get(`${API}/users/profile/`, {
        headers: authHeaders({ 'Content-Type': 'application/json' }),
      });
      setUser(res.data);
      setFormData(toFormData(res.data));
      if (!res.data.first_name && !res.data.last_name) {
        toast.warn('Veuillez compléter votre prénom et nom dans le profil');
      }
    } catch (err) {
      if (err.response?.status !== 401) {
        toast.error('Erreur lors du chargement du profil');
      }
    } finally {
      setIsLoading(false);
    }
  };

  const fetchOrders = async () => {
    setIsLoading(true);
    try {
      const res = await axios.get(`${API}/commandes/mes-commandes/`, { headers: authHeaders() });
      setOrders(Array.isArray(res.data) ? res.data : []);
    } catch (err) {
      console.error('Erreur commandes:', err.response?.data || err.message);
      setOrders([]);
      if (err.response?.status !== 401) {
        toast.error('Impossible de charger les commandes');
      }
    } finally {
      setIsLoading(false);
    }
  };

  /** Envoie le formulaire (et l'avatar éventuel). Renvoie true en cas de succès. */
  const updateProfile = async (avatarFile) => {
    setIsLoading(true);
    const form = new FormData();
    form.append('first_name', formData.first_name);
    form.append('last_name', formData.last_name);
    if (avatarFile) form.append('avatar', avatarFile);
    if (formData.phone) form.append('phone', formData.phone);
    if (formData.country_code) form.append('country_code', formData.country_code);
    if (formData.location) form.append('location', formData.location);

    try {
      await axios.put(`${API}/users/profile/`, form, {
        headers: authHeaders({ 'Content-Type': 'multipart/form-data' }),
      });
      toast.success('Profil mis à jour avec succès');
      await fetchProfile();
      return true;
    } catch (error) {
      console.error('Erreur mise à jour:', error.response?.data || error.message);
      toast.error(error.response?.data?.message || 'Erreur lors de la mise à jour du profil');
      return false;
    } finally {
      setIsLoading(false);
    }
  };

  useEffect(() => {
    const checkAuthAndFetch = async () => {
      if (!localStorage.getItem('access_token')) {
        navigate('/login');
        return;
      }
      await fetchProfile();
      await fetchOrders();
    };
    checkAuthAndFetch();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [navigate]);

  return { user, orders, formData, setFormData, isLoading, updateProfile };
}
