import { useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { ArrowLeft, ChevronRight, Fence } from 'lucide-react';
import Header from '../Header';
import Footer from '../Footer';
import useCategoryListings from '../../hooks/useCategoryListings';
import CategoryHero from './CategoryHero';
import SubcategoryGrid from './SubcategoryGrid';
import SubcategoryFilter, { ALL } from './SubcategoryFilter';
import ListingCard from './ListingCard';
import ListingCardSkeleton from './ListingCardSkeleton';
import Pagination from './Pagination';

const LISTINGS_PER_PAGE = 8;
const DEFAULT_COLOR = 'bg-gray-100 text-gray-600';
const DEFAULT_CTA_BUTTON =
  'bg-white text-blue-600 hover:bg-gray-100 px-6 py-3 rounded-lg font-medium transition-colors';

/**
 * Page générique d'une catégorie d'annonces (Immobilier, Mode, Sports…).
 * Chaque page de src/pages ne fait que fournir sa configuration :
 *
 * {
 *   name: 'Sports & Loisirs',        // nom exact de la catégorie dans l'API
 *   slug: 'sports',                   // préfixe des URLs (/sports/categorie/...)
 *   seeAllCategoriesPath: '/...',     // optionnel, défaut `/${slug}/toutes-categories`
 *   texts: { description, searchPlaceholder, categoriesTitle, listingsTitle },
 *   icons: { 'Sous-catégorie': IconComponent },   // icône par sous-catégorie
 *   colors: { 'Sous-catégorie': 'bg-… text-…' },  // couleur par sous-catégorie
 *   defaultIcon: IconComponent,       // optionnel, défaut Fence
 *   ctaButtonClassName: '…',          // optionnel, style du bouton "Publier une annonce"
 * }
 */
const CategoryPage = ({ config }) => {
  const navigate = useNavigate();
  const { name, slug, texts, icons = {}, colors = {}, defaultIcon = Fence } = config;
  const { category, subcategories, listings, loading, error } = useCategoryListings(name);
  const [selectedType, setSelectedType] = useState(ALL);
  const [currentPage, setCurrentPage] = useState(1);

  if (error) return <ErrorState message={error} />;

  const filtered =
    selectedType === ALL
      ? listings
      : listings.filter((l) => l.type && l.type.toLowerCase() === selectedType.toLowerCase());
  const totalPages = Math.ceil(filtered.length / LISTINGS_PER_PAGE);
  const pageItems = filtered.slice((currentPage - 1) * LISTINGS_PER_PAGE, currentPage * LISTINGS_PER_PAGE);

  const tiles = subcategories.map((sub) => ({
    name: sub.name,
    icon: icons[sub.name] || defaultIcon,
    color: colors[sub.name] || DEFAULT_COLOR,
    count: listings.filter((l) => l.type === sub.name).length.toString(),
  }));

  const selectType = (type) => {
    setSelectedType(type);
    setCurrentPage(1);
  };

  return (
    <div className="min-h-screen bg-gradient-to-b from-gray-50 to-white">
      <Header />

      <main className="container mx-auto px-4 py-8">
        {/* Fil d'Ariane */}
        <div className="flex items-center gap-2 mb-8">
          <button
            onClick={() => navigate('/')}
            className="flex items-center gap-2 text-gray-500 hover:text-blue-600 transition-colors"
          >
            <ArrowLeft className="h-4 w-4" />
            <span className="hidden sm:inline">Retour à l'accueil</span>
          </button>
          <span className="text-gray-300">/</span>
          <span className="text-gray-700 font-medium">{category?.name || name}</span>
        </div>

        <CategoryHero
          title={category?.name || name}
          description={category?.description || texts.description}
          searchPlaceholder={texts.searchPlaceholder}
        />

        <SubcategoryGrid
          title={`Nos catégories ${texts.categoriesTitle}`}
          items={tiles}
          slug={slug}
          seeAllPath={config.seeAllCategoriesPath || `/${slug}/toutes-categories`}
        />

        <SubcategoryFilter subcategories={subcategories} selected={selectedType} onSelect={selectType} />

        {/* Annonces */}
        <section className="mb-16">
          <div className="flex justify-between items-center mb-8">
            <h2 className="text-2xl font-bold text-gray-800 font-serif">
              {selectedType === ALL ? texts.listingsTitle : selectedType}
            </h2>
            <button
              onClick={() => navigate(`/${slug}/toutes-les-annonces`)}
              className="text-blue-600 hover:text-blue-800 flex items-center"
            >
              Tout voir <ChevronRight className="h-4 w-4 ml-1" />
            </button>
          </div>

          {loading ? (
            <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 xl:grid-cols-4 gap-8">
              {[...Array(LISTINGS_PER_PAGE)].map((_, i) => (
                <ListingCardSkeleton key={i} />
              ))}
            </div>
          ) : listings.length === 0 ? (
            <div className="text-center py-12 bg-white rounded-xl shadow">
              <p className="text-gray-500">Aucune annonce disponible pour le moment</p>
            </div>
          ) : (
            <>
              <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 xl:grid-cols-4 gap-8">
                {pageItems.map((listing) => (
                  <ListingCard key={listing.id} listing={listing} />
                ))}
              </div>
              <Pagination currentPage={currentPage} totalPages={totalPages} onPageChange={setCurrentPage} />
            </>
          )}
        </section>

        {/* Appel à l'action */}
        <section className="bg-gradient-to-r from-blue-600 to-blue-800 rounded-xl p-8 text-center text-white mb-12">
          <h2 className="text-2xl font-bold mb-4 font-serif">Vous avez un bien à vendre ou louer ?</h2>
          <p className="mb-6 max-w-2xl mx-auto">
            Publiez votre annonce gratuitement et touchez des milliers de clients potentiels
          </p>
          <button onClick={() => navigate('/publier')} className={config.ctaButtonClassName || DEFAULT_CTA_BUTTON}>
            Publier une annonce
          </button>
        </section>
      </main>

      <Footer />
    </div>
  );
};

const ErrorState = ({ message }) => (
  <div className="min-h-screen bg-gradient-to-b from-gray-50 to-white">
    <Header />
    <div className="container mx-auto px-4 py-8">
      <div className="bg-red-100 border border-red-400 text-red-700 px-4 py-3 rounded max-w-md mx-auto text-center">
        <p>Erreur lors du chargement des données</p>
        <p className="text-sm">{message}</p>
        <button
          onClick={() => window.location.reload()}
          className="mt-2 bg-red-600 text-white px-4 py-2 rounded hover:bg-red-700"
        >
          Réessayer
        </button>
      </div>
    </div>
    <Footer />
  </div>
);

export default CategoryPage;
