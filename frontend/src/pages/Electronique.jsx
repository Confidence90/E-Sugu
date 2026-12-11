import CategoryPage from '../components/category/CategoryPage';
import { Battery, Cable, Camera, Fence, Gamepad2, Heater, Laptop, TabletSmartphone, Tv, Watch } from 'lucide-react';

const config = {
  name: 'Electronique',
  slug: 'electronique',
  seeAllCategoriesPath: '/electroniques/toutes-categories',
  texts: {
    description: 'Découvrez notre sélection exclusive de Electronique',
    searchPlaceholder: 'Rechercher des appareil Electronique...',
    categoriesTitle: 'Electroniques',
    listingsTitle: 'Tous nos appareil electronique',
  },
  icons: {
    'Téléphones & Tablettes': TabletSmartphone,
    'Ordinateurs': Laptop,
    'Accessoires Informatiques': Cable,
    'Jeux & Vidéo': Gamepad2,
    'Tv, box & vidéo projecteurs': Tv,
    'Appareils photos et Cameras': Camera,
    'Montres': Watch,
    'Autres électronique': Heater,
    'Accessoires Téléphoniques': Battery,
  },
  colors: {
    'Téléphones & Tablettes': 'bg-blue-100 text-blue-600',
    'Ordinateurs': 'bg-purple-100 text-purple-600',
    'Accessoires Informatiques': 'bg-green-100 text-green-600',
    'Jeux & Vidéo': 'bg-indigo-100 text-indigo-600',
    'Tv, box & vidéo projecteurs': 'bg-orange-100 text-orange-600',
    'Appareils photos et Cameras': 'bg-pink-100 text-pink-600',
    'Montres': 'bg-yellow-100 text-yellow-600',
    'Autres électronique': 'bg-red-100 text-red-600',
  },
};

const Electronique = () => <CategoryPage config={config} />;

export default Electronique;
