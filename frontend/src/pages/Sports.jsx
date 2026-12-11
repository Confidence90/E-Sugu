import CategoryPage from '../components/category/CategoryPage';
import { Fence } from 'lucide-react';
import { FaPalette } from 'react-icons/fa';
import { FaBicycle, FaCompactDisc, FaDrum, FaFootball, FaTruckPlane } from 'react-icons/fa6';
import { MdSportsGymnastics } from 'react-icons/md';

const config = {
  name: 'Sports & Loisirs',
  slug: 'sports',
  texts: {
    description: 'Découvrez notre sélection exclusive du Sports & Loisirs',
    searchPlaceholder: 'Rechercher des produits de Sports & Loisirs...',
    categoriesTitle: 'Sports & Loisirs',
    listingsTitle: 'Tout pour votre look',
  },
  icons: {
    'DVDs, CDs, & Livres': FaCompactDisc,
    'Vélos & trottinettes': FaBicycle,
    'Instruments de musique': FaDrum,
    'Sports & Fitness': MdSportsGymnastics,
    'Art & Artisanat': FaPalette,
    'Voyage & Tourisme': FaTruckPlane,
    'Autres Sports & Loisirs': FaFootball,
  },
  colors: {
    'DVDs, CDs, & Livres': 'bg-blue-100 text-blue-600',
    'Vélos & trottinettes': 'bg-purple-100 text-purple-600',
    'Instruments de musique': 'bg-green-100 text-green-600',
    'Sports & Fitness': 'bg-indigo-100 text-indigo-600',
    'Art & Artisanat': 'bg-orange-100 text-orange-600',
    'Voyage & Tourisme': 'bg-pink-100 text-pink-600',
    'Autres Sports & Loisirs': 'bg-yellow-100 text-yellow-600',
    'Autres électronique': 'bg-red-100 text-red-600',
  },
};

const Sports = () => <CategoryPage config={config} />;

export default Sports;
