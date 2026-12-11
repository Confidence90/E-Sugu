import { useEffect, useState } from 'react';
import axios from 'axios';
import { toast } from 'react-toastify';
import { API, authHeaders } from './api';

/** Annonces favorites, chargées quand l'onglet "wishlist" est ouvert. */
export default function useFavorites(activeTab) {
  const [favoriteListings, setFavoriteListings] = useState([]);
  const [isLoadingFavorites, setIsLoadingFavorites] = useState(false);

  const fetchFavoriteListings = async () => {
    setIsLoadingFavorites(true);
    try {
      const response = await axios.get(`${API}/favorites/listings/`, { headers: authHeaders() });
      setFavoriteListings(response.data.results || []);
    } catch (error) {
      console.error('Erreur lors du chargement des favoris:', error);
      if (error.response?.status !== 401) {
        toast.error('Erreur lors du chargement des favoris');
      }
    } finally {
      setIsLoadingFavorites(false);
    }
  };

  const removeFavorite = async (listingId) => {
    try {
      await axios.delete(`${API}/favorites/listings/remove/${listingId}/`, { headers: authHeaders() });
      setFavoriteListings((prev) => prev.filter((fav) => fav.listing.id !== listingId));
      toast.success('Annonce retirée des favoris');
    } catch (error) {
      console.error('Erreur lors de la suppression des favoris:', error);
      if (error.response?.status !== 401) {
        toast.error('Erreur lors de la suppression des favoris');
      }
    }
  };

  useEffect(() => {
    if (activeTab === 'wishlist') fetchFavoriteListings();
     
  }, [activeTab]);

  return { favoriteListings, isLoadingFavorites, fetchFavoriteListings, removeFavorite };
}
