import { useNavigate } from 'react-router-dom';
import { ChevronRight } from 'lucide-react';

/**
 * Grille de tuiles, une par sous-catégorie.
 * items : [{ name, icon, color, count }]
 */
const SubcategoryGrid = ({ title, items, slug, seeAllPath }) => {
  const navigate = useNavigate();
  if (items.length === 0) return null;

  return (
    <section className="mb-16">
      <div className="flex justify-between items-center mb-8">
        <h2 className="text-2xl font-bold text-gray-800 font-serif">{title}</h2>
        <button onClick={() => navigate(seeAllPath)} className="text-blue-600 hover:text-blue-800 flex items-center">
          Tout voir <ChevronRight className="h-4 w-4 ml-1" />
        </button>
      </div>

      <div className="grid grid-cols-2 sm:grid-cols-3 md:grid-cols-4 lg:grid-cols-4 gap-6">
        {items.map(({ name, icon, color, count }) => {
          const Icon = icon;
          return (
            <div
              key={name}
              onClick={() => navigate(`/${slug}/categorie/${name.toLowerCase()}`)}
              className="bg-white rounded-xl shadow-lg overflow-hidden hover:shadow-xl transition-all duration-300 transform hover:-translate-y-1 border border-gray-100 cursor-pointer"
            >
              <div className="p-6 text-center">
                <div
                  className={`w-16 h-16 rounded-full ${color} mx-auto mb-4 flex items-center justify-center transition-transform hover:scale-110`}
                >
                  <Icon className="h-8 w-8" />
                </div>
                <h3 className="font-bold text-lg text-gray-800 mb-1">{name}</h3>
                <div className="flex items-center justify-center">
                  <p className="text-sm text-gray-500 mr-1">{count} annonces</p>
                  <ChevronRight className="h-4 w-4 text-gray-400 group-hover:text-blue-500 transition-colors" />
                </div>
              </div>
            </div>
          );
        })}
      </div>
    </section>
  );
};

export default SubcategoryGrid;
