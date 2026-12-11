import CategoryPage from '../components/category/CategoryPage';
import { Bed, Building, Building2, Castle, Fence, Home, Store, Trees, Warehouse } from 'lucide-react';

const config = {
  name: 'Immobilier',
  slug: 'immobilier',
  texts: {
    description: 'Découvrez notre sélection exclusive de biens immobiliers',
    searchPlaceholder: 'Rechercher un bien immobilier...',
    categoriesTitle: 'immobilières',
    listingsTitle: 'Tous nos biens immobiliers',
  },
  icons: {
    'Villas': Home,
    'Appartements': Building,
    'Terrains': Trees,
    'Immeubles': Building2,
    'Bureaux': Store,
    'Chambres': Bed,
    'Appartements meublés': Warehouse,
    'Bureaux & Commerces': Castle,
  },
  colors: {
    'Villas': 'bg-blue-100 text-blue-600',
    'Appartements': 'bg-purple-100 text-purple-600',
    'Terrains': 'bg-green-100 text-green-600',
    'Immeubles': 'bg-indigo-100 text-indigo-600',
    'Bureaux': 'bg-orange-100 text-orange-600',
    'Chambres': 'bg-pink-100 text-pink-600',
    'Appartements meublés': 'bg-red-100 text-red-600',
    'Bureaux & Commerces': 'bg-yellow-100 text-yellow-600',
  },
  ctaButtonClassName: 'border border-white text-white hover:bg-white hover:text-blue-600 px-4 py-2  rounded-md text-base sm:text-lgfont-medium transition-colors',
};

const Immobilier = () => <CategoryPage config={config} />;

export default Immobilier;
