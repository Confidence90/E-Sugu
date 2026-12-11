import CategoryPage from '../components/category/CategoryPage';
import { FaCarSide, FaChalkboardTeacher } from 'react-icons/fa';
import { GiBroom, GiCookingPot, GiPlantSeed } from 'react-icons/gi';
import { MdMiscellaneousServices } from 'react-icons/md';

const config = {
  name: 'Service',
  slug: 'service',
  texts: {
    description: 'Découvrez nos différentes  Services',
    searchPlaceholder: 'Rechercher des Style à la Une...',
    categoriesTitle: 'Style à la Une',
    listingsTitle: 'Tout pour votre look',
  },
  icons: {
    'Covoiturage': FaCarSide,
    'Cours particuliers': FaChalkboardTeacher,
    'Menage & Cuisine': GiCookingPot,
    'Travaux, bricolage et jardinage': GiPlantSeed,
    'Autres services': MdMiscellaneousServices,
  },
  colors: {
    'Covoiturage': 'bg-blue-100 text-blue-600',
    'Cours particuliers': 'bg-purple-100 text-purple-600',
    'Menage & Cuisine': 'bg-green-100 text-green-600',
    'Travaux, bricolage et jardinage': 'bg-indigo-100 text-indigo-600',
    'Autres services': 'bg-pink-100 text-pink-600',
  },
  defaultIcon: GiBroom,
};

const Service = () => <CategoryPage config={config} />;

export default Service;
