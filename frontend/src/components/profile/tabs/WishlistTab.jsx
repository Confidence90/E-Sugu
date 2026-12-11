import EmptyState, { Spinner } from './EmptyState';

const PLACEHOLDER = 'https://via.placeholder.com/300';

const FavoriteCard = ({ listing, onOpen, onRemove }) => (
  <div className="bg-white border border-gray-200 rounded-lg overflow-hidden hover:shadow-md transition-shadow">
    <img
      src={listing.images?.[0]?.image || PLACEHOLDER}
      alt={listing.title}
      className="w-full h-48 object-cover"
      onError={(e) => {
        e.target.src = PLACEHOLDER;
      }}
    />
    <div className="p-4">
      <h4 className="font-medium mb-2 line-clamp-1">{listing.title}</h4>
      <p className="text-gray-600 text-sm mb-2 line-clamp-2">{listing.description}</p>
      <div className="flex justify-between items-center">
        <p className="text-purple-600 font-bold">{parseFloat(listing.price).toLocaleString()} FCFA</p>
        <span className="text-xs bg-gray-100 px-2 py-1 rounded capitalize">
          {listing.condition === 'used' ? 'Occasion' : 'Neuf'}
        </span>
      </div>
      <div className="flex justify-between items-center mt-4">
        <button onClick={onOpen} className="text-purple-600 hover:text-purple-800 text-sm font-medium">
          Voir détails
        </button>
        <button onClick={onRemove} className="text-red-500 hover:text-red-700" title="Retirer des favoris">
          <i className="fas fa-trash"></i>
        </button>
      </div>
    </div>
  </div>
);

const WishlistTab = ({ favorites, isLoading, onRefresh, onRemove, onOpenListing, onBrowse }) => (
  <div className="p-6">
    <div className="flex justify-between items-center mb-6">
      <h3 className="text-xl font-bold">Mes Favoris</h3>
      <button
        onClick={onRefresh}
        className="text-purple-600 hover:text-purple-800 text-sm font-medium flex items-center"
      >
        <i className="fas fa-sync-alt mr-1"></i> Actualiser
      </button>
    </div>

    {isLoading ? (
      <Spinner message="Chargement des favoris..." />
    ) : favorites.length > 0 ? (
      <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-6">
        {favorites.map((favorite) => (
          <FavoriteCard
            key={favorite.id}
            listing={favorite.listing}
            onOpen={() => onOpenListing(favorite.listing.id)}
            onRemove={() => onRemove(favorite.listing.id)}
          />
        ))}
      </div>
    ) : (
      <EmptyState
        icon="fa-heart"
        message="Votre liste de favoris est vide"
        actionLabel="Parcourir les produits"
        onAction={onBrowse}
      />
    )}
  </div>
);

export default WishlistTab;
