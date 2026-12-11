import { useEffect, useState } from 'react';
import axios from 'axios';
import { API_BASE_URL } from '../config/api';

const FALLBACK_IMAGE = 'https://source.unsplash.com/random/600x400/?property';

// Convertit une annonce de l'API en objet affichable par ListingCard.
const toListing = (item, categoryName) => ({
  id: item.id,
  title: item.title,
  description: item.description,
  price: parseFloat(item.price),
  // `subcategory` est le nom de la sous-catégorie (ou null si l'annonce est dans la catégorie parente)
  type: item.subcategory || categoryName,
  image: item.images?.[0]?.image || FALLBACK_IMAGE,
  location: item.location,
  isFeatured: item.is_featured,
  bedrooms: item.bedrooms || 0,
  bathrooms: item.bathrooms || 0,
  area: item.area ? `${item.area}m²` : '0m²',
});

/**
 * Charge une catégorie (avec ses sous-catégories) et ses annonces.
 * @param {string} categoryName nom exact de la catégorie côté API (ex. "Sports & Loisirs")
 */
export default function useCategoryListings(categoryName) {
  const [category, setCategory] = useState(null);
  const [subcategories, setSubcategories] = useState([]);
  const [listings, setListings] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);

  useEffect(() => {
    let cancelled = false;

    const fetchData = async () => {
      try {
        const [categoryRes, listingsRes] = await Promise.all([
          axios.get(`${API_BASE_URL}/api/categories/categories/${encodeURIComponent(categoryName)}/`),
          axios.get(`${API_BASE_URL}/api/listings/`, { params: { category: categoryName } }),
        ]);
        if (cancelled) return;
        setCategory(categoryRes.data);
        setSubcategories(categoryRes.data.subcategories || []);
        setListings(listingsRes.data.results.map((item) => toListing(item, categoryName)));
      } catch (err) {
        if (cancelled) return;
        console.error('Erreur:', err);
        setError(err.message);
      } finally {
        if (!cancelled) setLoading(false);
      }
    };

    fetchData();
    return () => {
      cancelled = true;
    };
  }, [categoryName]);

  return { category, subcategories, listings, loading, error };
}

export { FALLBACK_IMAGE };
