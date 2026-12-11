import { useNavigate } from 'react-router-dom';
import { Star, Heart, MapPin, Bed, Bath, Ruler } from 'lucide-react';
import { FALLBACK_IMAGE } from '../../hooks/useCategoryListings';

const ListingCard = ({ listing }) => {
  const navigate = useNavigate();
  const openDetails = () => navigate(`/property/${listing.id}`);

  return (
    <div
      className="bg-white rounded-xl shadow-lg overflow-hidden hover:shadow-xl transition-all duration-300 transform hover:-translate-y-1 border border-gray-100 cursor-pointer"
      onClick={openDetails}
    >
      <div className="relative h-60 overflow-hidden">
        <img
          src={listing.image}
          alt={listing.title}
          className="w-full h-full object-cover transition-transform duration-500 hover:scale-105"
          onError={(e) => {
            e.target.src = FALLBACK_IMAGE;
          }}
        />
        {listing.isFeatured && (
          <div className="absolute top-3 left-3 bg-gradient-to-r from-blue-600 to-blue-800 text-white text-xs font-semibold px-3 py-1 rounded-full flex items-center shadow-md">
            <Star className="h-3 w-3 mr-1 fill-current" />
            Vedette
          </div>
        )}
        <button
          className="absolute top-3 right-3 p-2 bg-white/90 backdrop-blur-sm rounded-full shadow-md hover:bg-white transition-colors group"
          onClick={(e) => {
            e.stopPropagation();
            // TODO : ajouter aux favoris
          }}
        >
          <Heart className="h-5 w-5 text-gray-600 group-hover:text-red-500 transition-colors" />
        </button>
      </div>

      <div className="p-5">
        <div className="flex justify-between items-start mb-2">
          <h3 className="font-bold text-xl text-gray-900 line-clamp-1">{listing.title}</h3>
          <span className="bg-blue-100 text-blue-800 text-xs font-medium px-2.5 py-0.5 rounded-full">
            {listing.type}
          </span>
        </div>

        <div className="flex items-center text-gray-600 mb-3">
          <MapPin className="h-4 w-4 mr-1 text-blue-500" />
          <span className="text-sm">{listing.location}</span>
        </div>

        <p className="text-gray-500 text-sm mb-4 line-clamp-2 h-12">{listing.description}</p>

        <div className="grid grid-cols-3 gap-2 mb-4">
          <Feature icon={Bed} label={`${listing.bedrooms} ch.`} />
          <Feature icon={Bath} label={`${listing.bathrooms} s.b.`} />
          <Feature icon={Ruler} label={listing.area} />
        </div>

        <div className="flex justify-between items-center pt-3 border-t border-gray-100">
          <span className="font-bold text-xl text-blue-600">{listing.price.toLocaleString()} FCFA</span>
          <button
            className="text-sm font-medium bg-blue-600 hover:bg-blue-700 text-white px-4 py-2 rounded-lg transition-colors"
            onClick={(e) => {
              e.stopPropagation();
              openDetails();
            }}
          >
            Voir détail
          </button>
        </div>
      </div>
    </div>
  );
};

const Feature = ({ icon, label }) => {
  const Icon = icon;
  return (
    <div className="flex flex-col items-center bg-gray-50 p-2 rounded-lg">
      <Icon className="h-5 w-5 text-blue-600 mb-1" />
      <span className="text-xs font-medium">{label}</span>
    </div>
  );
};

export default ListingCard;
