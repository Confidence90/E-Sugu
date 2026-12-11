import CategoryPage from '../components/category/CategoryPage';
import { Briefcase, Eye, EyeClosed, Footprints, Shirt, SoapDispenserDroplet, Watch } from 'lucide-react';

const config = {
  name: 'Mode',
  slug: 'mode',
  texts: {
    description: 'Découvrez notre sélection exclusive de la Mode',
    searchPlaceholder: 'Rechercher des Style à la Une...',
    categoriesTitle: 'Style à la Une',
    listingsTitle: 'Tout pour votre look',
  },
  icons: {
    'Vêtements Homme': Shirt,
    'Vêtements Femme': Shirt,
    'Chaussures Homme': Footprints,
    'Montres & Bijoux': Watch,
    'Cosmétiques & Parfums': SoapDispenserDroplet,
    'Chaussures Femme': Footprints,
    'Tissus & Foulards': Watch,
    'Accessoires Cheveux, Coiffure, & Cils': EyeClosed,
    'Lunettes': Eye,
  },
  colors: {
    'Vêtements Homme': 'bg-blue-100 text-blue-600',
    'Vêtements Femme': 'bg-purple-100 text-purple-600',
    'Chaussures Homme': 'bg-green-100 text-green-600',
    'Montres & Bijoux': 'bg-indigo-100 text-indigo-600',
    'Cosmétiques & Parfums': 'bg-orange-100 text-orange-600',
    'Chaussures Femme': 'bg-pink-100 text-pink-600',
    'Tissus & Foulards': 'bg-yellow-100 text-yellow-600',
    'Lunettes': 'bg-red-100 text-red-600',
  },
  defaultIcon: Briefcase,
};

const Mode = () => <CategoryPage config={config} />;

export default Mode;
