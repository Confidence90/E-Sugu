import CategoryPage from '../components/category/CategoryPage';
import { Fence } from 'lucide-react';
import { FaBath, FaHeart } from 'react-icons/fa';
import { MdBrush, MdContentCut, MdFaceRetouchingNatural, MdLocalPharmacy, MdSpa } from 'react-icons/md';
import { TbPerfume } from 'react-icons/tb';

const config = {
  name: 'Santé & Beauté',
  slug: 'sante',
  texts: {
    description: 'Découvrez notre sélection exclusive concernant la Santé & Beauté ',
    searchPlaceholder: 'Rechercher des Style à la Une...',
    categoriesTitle: 'Santé & Beauté',
    listingsTitle: 'Tout pour votre look',
  },
  icons: {
    'Bain et Corps': FaBath,
    'Bien-être Sexsuel': FaHeart,
    'Vitamines & Suppléments': MdLocalPharmacy,
    'Parfum': TbPerfume,
    'Soin de la Peau': MdFaceRetouchingNatural,
    'Massage': MdSpa,
    'Beauté des Cheveux': MdContentCut,
    'Makeup': MdBrush,
  },
  colors: {
    'Bain et Corps': 'bg-blue-100 text-blue-600',
    'Bien-être Sexsuel': 'bg-purple-100 text-purple-600',
    'Vitamines & Suppléments': 'bg-green-100 text-green-600',
    'Parfum': 'bg-indigo-100 text-indigo-600',
    'Soin de la Peau': 'bg-orange-100 text-orange-600',
    'Massage': 'bg-pink-100 text-pink-600',
    'Beauté des Cheveux': 'bg-yellow-100 text-yellow-600',
    'Makeup': 'bg-red-100 text-red-600',
  },
};

const Sante = () => <CategoryPage config={config} />;

export default Sante;
