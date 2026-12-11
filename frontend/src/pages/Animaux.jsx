import CategoryPage from '../components/category/CategoryPage';
import { Fence } from 'lucide-react';
import { FaDog } from 'react-icons/fa';
import { GiAnimalSkull, GiChicken, GiSheep } from 'react-icons/gi';
import { MdPets } from 'react-icons/md';

const config = {
  name: 'Animaux',
  slug: 'animaux',
  texts: {
    description: 'Découvrez notre sélection exclusive de Animaux',
    searchPlaceholder: 'Rechercher des Style à la Une...',
    categoriesTitle: 'Style à la Une',
    listingsTitle: 'Tout pour votre look',
  },
  icons: {
    'Chiens': FaDog,
    'Moutons': GiSheep,
    'Poules, Lapins & Pigeons': GiChicken,
    'Matériel pour animaux': MdPets,
    'Autres animaux': GiAnimalSkull,
  },
  colors: {
    'Chiens': 'bg-blue-100 text-blue-600',
    'Moutons': 'bg-purple-100 text-white-600',
    'Poules, Lapins & Pigeons': 'bg-green-100 text-green-600',
    'Matériel pour animaux': 'bg-indigo-100 text-indigo-600',
    'Autres animaux': 'bg-orange-100 text-orange-600',
  },
};

const Animaux = () => <CategoryPage config={config} />;

export default Animaux;
