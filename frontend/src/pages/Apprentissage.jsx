import CategoryPage from '../components/category/CategoryPage';
import { FaChalkboardTeacher, FaLanguage, FaLaptopCode } from 'react-icons/fa';
import { GiDramaMasks, GiMaterialsScience } from 'react-icons/gi';
import { MdMenuBook, MdSchool } from 'react-icons/md';

const config = {
  name: 'Apprentissage',
  slug: 'apprentissage',
  texts: {
    description: 'Découvrez notre sélection exclusive d\' Appentissage',
    searchPlaceholder: 'Rechercher des Style à la Une...',
    categoriesTitle: 'Apprentissage',
    listingsTitle: 'Tout pour votre look',
  },
  icons: {
    'Cours de langues': FaLanguage,
    'Tutorat, leçons particulières': FaChalkboardTeacher,
    'Formation professionnelle': MdSchool,
    'Mathématiques, Physique, Chimie': GiMaterialsScience,
    'Musique, Théatre, Danse': GiDramaMasks,
    'Soutien Scolaire': MdMenuBook,
  },
  colors: {
    'Cours de langues': 'bg-blue-100 text-blue-600',
    'Tutorat, leçons particulières': 'bg-purple-100 text-purple-600',
    'Formation professionnelle': 'bg-green-100 text-green-600',
    'Mathématiques, Physique, Chimie': 'bg-indigo-100 text-indigo-600',
    'Musique, Théatre, Danse': 'bg-orange-100 text-orange-600',
    'Soutien Scolaire': 'bg-pink-100 text-pink-600',
  },
  defaultIcon: FaLaptopCode,
};

const Apprentissage = () => <CategoryPage config={config} />;

export default Apprentissage;
