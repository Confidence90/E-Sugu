// Classes écrites en entier pour que Tailwind les détecte au build
const COLORS = {
  purple: { card: 'bg-purple-50', badge: 'bg-purple-100', icon: 'text-purple-600' },
  blue: { card: 'bg-blue-50', badge: 'bg-blue-100', icon: 'text-blue-600' },
  green: { card: 'bg-green-50', badge: 'bg-green-100', icon: 'text-green-600' },
  indigo: { card: 'bg-indigo-50', badge: 'bg-indigo-100', icon: 'text-indigo-600' },
};

const StatCard = ({ label, value, icon, color }) => (
  <div className={`${COLORS[color].card} rounded-lg p-4 hover:-translate-y-1 transition-transform`}>
    <div className="flex justify-between items-center">
      <div>
        <p className="text-gray-500 text-sm">{label}</p>
        <p className="font-bold text-xl">{value}</p>
      </div>
      <div className={`${COLORS[color].badge} p-3 rounded-full`}>
        <i className={`fas ${icon} ${COLORS[color].icon}`}></i>
      </div>
    </div>
  </div>
);

const ProfileStats = ({ orders, favoritesCount, discussions }) => {
  const spent = orders.reduce((total, order) => total + (order.total_amount || 0), 0).toFixed(2) + ' FCFA';
  const messageCount = discussions.reduce((total, d) => total + (d.messages?.length || 0), 0);

  return (
    <div className="bg-white rounded-xl shadow-md mt-6 p-6">
      <h3 className="font-bold text-lg mb-4">Statistiques</h3>
      <div className="space-y-4">
        <StatCard label="Commandes" value={orders.length} icon="fa-shopping-bag" color="purple" />
        <StatCard label="Favoris" value={favoritesCount} icon="fa-heart" color="blue" />
        <StatCard label="Dépenses" value={spent} icon="fa-euro-sign" color="green" />
        <StatCard label="Messages" value={messageCount} icon="fa-comments" color="indigo" />
      </div>
    </div>
  );
};

export default ProfileStats;
