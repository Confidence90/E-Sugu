import CategoryPage from '../components/category/CategoryPage';
import { TabletSmartphone } from 'lucide-react';
import { MdWork } from 'react-icons/md';

const config = {
  name: 'Emplois',
  slug: 'emplois',
  texts: {
    description: 'Découvrez notre sélection exclusive d\' Emplois',
    searchPlaceholder: 'Rechercher des Style à la Une...',
    categoriesTitle: 'Emplois',
    listingsTitle: 'Tout pour votre look',
  },
  icons: {
    'Formations': TabletSmartphone,
  },
  colors: {
    'Formations': 'bg-blue-100 text-blue-600',
  },
  defaultIcon: MdWork,
};

const Emplois = () => <CategoryPage config={config} />;

export default Emplois;
