import CategoryPage from '../components/category/CategoryPage';
import { Battery, BikeIcon, BusFront, Camera, Car, CarFront, Fence, Heater, Ship, ToolCase } from 'lucide-react';

const config = {
  name: 'Véhicule',
  slug: 'vehicules',
  texts: {
    description: 'Découvrez notre sélection exclusive de Véhicule',
    searchPlaceholder: 'Rechercher des  Véhicules...',
    categoriesTitle: 'Véhicules',
    listingsTitle: 'Tous nos Véhicules',
  },
  icons: {
    'Voitures': Car,
    'Motos & Scooters': BikeIcon,
    'Location de véhicules': CarFront,
    'Accessoires & pièces détachées': ToolCase,
    'Camions & Bus': BusFront,
    'Appareils photos et Cameras': Camera,
    'Bateaux': Ship,
    'Autres électronique': Heater,
    'Accessoires Téléphoniques': Battery,
  },
  colors: {
    'Voitures': 'bg-blue-100 text-blue-600',
    'Motos & Scooters': 'bg-purple-100 text-purple-600',
    'Location de véhicules': 'bg-green-100 text-green-600',
    'Camions & Bus': 'bg-indigo-100 text-indigo-600',
    'Accessoires & pièces détachées': 'bg-orange-100 text-orange-600',
    'Bateaux': 'bg-pink-100 text-pink-600',
    'Montres': 'bg-yellow-100 text-yellow-600',
    'Autres électronique': 'bg-red-100 text-red-600',
  },
};

const Véhicule = () => <CategoryPage config={config} />;

export default Véhicule;
