import EmptyState from './EmptyState';

const STATUS_COLORS = {
  completed: 'bg-green-100 text-green-800',
  cancelled: 'bg-red-100 text-red-800',
  processing: 'bg-yellow-100 text-yellow-800',
  shipped: 'bg-blue-100 text-blue-800',
};

const OrderRow = ({ order }) => (
  <div className="bg-white border border-gray-200 rounded-lg p-4 hover:shadow-md transition-shadow">
    <div className="flex flex-col md:flex-row md:items-center md:justify-between">
      <div className="flex items-center space-x-4 mb-4 md:mb-0">
        {order.items?.[0]?.product_image ? (
          <img src={order.items[0].product_image} alt="Product" className="w-16 h-16 object-cover rounded" />
        ) : (
          <div className="w-16 h-16 bg-gray-100 rounded flex items-center justify-center">
            <i className="fas fa-box-open text-gray-400"></i>
          </div>
        )}
        <div>
          <h4 className="font-medium">
            {order.items?.[0]?.product_name || 'Commande'}{' '}
            {order.items.length > 1 ? `+ ${order.items.length - 1} autres` : ''}
          </h4>
          <p className="text-gray-500 text-sm">Commande #{order.id}</p>
          <p className="text-gray-500 text-sm">{new Date(order.date).toLocaleDateString()}</p>
        </div>
      </div>
      <div className="flex flex-col md:items-end">
        <span className="font-bold">{order.total_amount.toFixed(2)} FCFA</span>
        <span
          className={`inline-block px-2 py-1 text-xs rounded-full ${
            STATUS_COLORS[order.status] || 'bg-gray-100 text-gray-800'
          } mt-1 capitalize`}
        >
          {order.status}
        </span>
      </div>
    </div>
  </div>
);

const OrdersTab = ({ orders, onBrowse }) => (
  <div className="p-6">
    <div className="flex justify-between items-center mb-6">
      <h3 className="text-xl font-bold">Mes Commandes</h3>
      <button className="text-purple-600 hover:text-purple-800 text-sm font-medium">Voir tout</button>
    </div>

    {orders.length > 0 ? (
      <div className="space-y-4">
        {orders.slice(0, 3).map((order) => (
          <OrderRow key={order.id} order={order} />
        ))}
      </div>
    ) : (
      <EmptyState
        icon="fa-shopping-bag"
        message="Vous n'avez pas encore passé de commande"
        actionLabel="Découvrir la boutique"
        onAction={onBrowse}
      />
    )}
  </div>
);

export default OrdersTab;
