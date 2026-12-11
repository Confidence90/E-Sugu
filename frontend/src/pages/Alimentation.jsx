import CategoryPage from '../components/category/CategoryPage';
import { Battery, Cable, Camera, Fence, Gamepad2, Heater, Laptop, TabletSmartphone, Tv, Watch } from 'lucide-react';

const config = {
  name: 'Alimentation',
  slug: 'alimentation',
  texts: {
    description: 'Découvrez notre sélection exclusive de Alimentation',
    searchPlaceholder: 'Rechercher des Style à la Une...',
    categoriesTitle: 'Style à la Une',
    listingsTitle: 'Tout pour votre look',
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

const Alimentation = () => <CategoryPage config={config} />;

export default Alimentation;
