import { DEFAULT_AVATAR, mediaUrl } from './api';
import { unreadCount } from './useDiscussions';

const MENU = [
  { tab: 'profile', icon: 'fa-user-circle', label: 'Mon Profil' },
  { tab: 'orders', icon: 'fa-shopping-bag', label: 'Mes Commandes' },
  { tab: 'wishlist', icon: 'fa-heart', label: 'Mes Favoris' },
  { tab: 'messages', icon: 'fa-comments', label: 'Messages' },
  { tab: 'addresses', icon: 'fa-map-marker-alt', label: 'Adresses' },
  { tab: 'payments', icon: 'fa-credit-card', label: 'Moyens de Paiement' },
  { tab: 'settings', icon: 'fa-cog', label: 'Paramètres' },
];

const ProfileSidebar = ({ user, activeTab, onSelectTab, onEditProfile, onLogout, discussions }) => {
  const unread = discussions.reduce((total, d) => total + unreadCount(d, user?.id), 0);

  return (
    <div className="bg-white rounded-xl shadow-md overflow-hidden">
      <div className="bg-gradient-to-r from-purple-600 to-indigo-700 py-6 flex flex-col items-center">
        <div className="relative">
          <img
            src={mediaUrl(user?.avatar)}
            alt="Profile"
            className="border-4 border-white rounded-full h-24 w-24 object-cover shadow-lg"
            onError={(e) => {
              e.target.src = DEFAULT_AVATAR;
            }}
          />
          <button className="absolute bottom-0 right-0 bg-white rounded-full p-2 shadow-md" onClick={onEditProfile}>
            <i className="fas fa-camera text-purple-600"></i>
          </button>
        </div>
        <h2 className="text-white font-bold text-xl mt-4">{user?.full_name || user?.username}</h2>
        <p className="text-purple-200">Membre depuis {new Date(user?.date_joined).getFullYear() || '2023'}</p>
      </div>
      <div className="p-6">
        <ul className="space-y-3">
          {MENU.map(({ tab, icon, label }) => (
            <li key={tab}>
              <button
                onClick={() => onSelectTab(tab)}
                className={`flex items-center ${tab === 'messages' ? 'justify-between' : 'space-x-3'} w-full ${
                  activeTab === tab ? 'text-purple-600 font-medium' : 'text-gray-600 hover:text-purple-600'
                }`}
              >
                <div className="flex items-center space-x-3">
                  <i className={`fas ${icon} w-6`}></i>
                  <span>{label}</span>
                </div>
                {tab === 'messages' && unread > 0 && (
                  <span className="bg-red-500 text-white text-xs rounded-full h-5 w-5 flex items-center justify-center">
                    {unread}
                  </span>
                )}
              </button>
            </li>
          ))}
          <li className="pt-4 border-t">
            <button onClick={onLogout} className="flex items-center space-x-3 text-red-500 hover:text-red-600 w-full">
              <i className="fas fa-sign-out-alt w-6"></i>
              <span>Déconnexion</span>
            </button>
          </li>
        </ul>
      </div>
    </div>
  );
};

export default ProfileSidebar;
