import CategoryPage from '../components/category/CategoryPage';
import { Fence } from 'lucide-react';
import { FaTshirt } from 'react-icons/fa';
import { GiBabyBottle, GiBathtub, GiSchoolBag, GiSocks } from 'react-icons/gi';
import { TbHorseToy } from 'react-icons/tb';

const config = {
  name: 'Enfants',
  slug: 'enfants',
  texts: {
    description: 'Découvrez notre sélection exclusive concernants les Enfants ',
    searchPlaceholder: 'Rechercher des Style à la Une...',
    categoriesTitle: 'Enfants',
    listingsTitle: 'Tout pour votre look',
  },
  icons: {
    'Vêtements Enfants': FaTshirt,
    'Chaussures Enfants': GiSocks,
    'Mobilier & Equipement bébé': GiBathtub,
    'Jeux et Jouets': TbHorseToy,
    'Fournitures Scolaires': GiSchoolBag,
    'Autres': GiBabyBottle,
  },
  colors: {
    'Vêtements Enfants': 'bg-blue-100 text-blue-600',
    'Chaussures Enfants': 'bg-purple-100 text-purple-600',
    'Mobilier & Equipement bébé': 'bg-green-100 text-green-600',
    'Jeux et Jouets': 'bg-indigo-100 text-indigo-600',
    'Fournitures Scolaires': 'bg-orange-100 text-orange-600',
    'Autres': 'bg-pink-100 text-pink-600',
  },
};

const Enfants = () => <CategoryPage config={config} />;

export default Enfants;
