import { Home, Search } from 'lucide-react';

const CategoryHero = ({ title, description, searchPlaceholder }) => (
  <div className="relative bg-gradient-to-r from-blue-600 to-blue-800 rounded-xl p-8 mb-12 text-white overflow-hidden">
    <div className="absolute right-0 top-0 opacity-10">
      <Home className="h-64 w-64" />
    </div>
    <div className="relative z-10 max-w-2xl mx-auto text-center">
      <div className="w-20 h-20 rounded-full bg-white bg-opacity-20 mx-auto mb-6 flex items-center justify-center">
        <Home className="h-10 w-10 text-white" />
      </div>
      <h1 className="text-4xl font-bold mb-4 font-serif">{title}</h1>
      <p className="text-lg text-blue-100 mb-6">{description}</p>

      <div className="relative max-w-xl mx-auto">
        <input
          type="text"
          placeholder={searchPlaceholder}
          className="w-full pl-12 pr-4 py-3 rounded-lg text-gray-800 focus:outline-none focus:ring-2 focus:ring-blue-500"
        />
        <Search className="absolute left-4 top-1/2 transform -translate-y-1/2 text-gray-400" />
        <button className="absolute right-2 top-1/2 transform -translate-y-1/2 bg-blue-600 hover:bg-blue-700 text-white px-4 py-1 rounded-md">
          Rechercher
        </button>
      </div>
    </div>
  </div>
);

export default CategoryHero;
