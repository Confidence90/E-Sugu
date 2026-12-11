const TABS = [
  { tab: 'profile', label: 'Profil' },
  { tab: 'orders', label: 'Commandes' },
  { tab: 'wishlist', label: 'Favoris' },
  { tab: 'messages', label: 'Messages' },
  { tab: 'settings', label: 'Paramètres' },
];

const ProfileTabs = ({ activeTab, onSelectTab }) => (
  <div className="border-b border-gray-200">
    <div className="flex space-x-8 px-6">
      {TABS.map(({ tab, label }) => (
        <button
          key={tab}
          onClick={() => onSelectTab(tab)}
          className={`py-4 px-1 ${
            activeTab === tab
              ? 'border-b-3 border-purple-600 text-purple-600 font-semibold'
              : 'text-gray-500 hover:text-purple-600'
          }`}
        >
          {label}
        </button>
      ))}
    </div>
  </div>
);

export default ProfileTabs;
