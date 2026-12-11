const EmptyState = ({ icon, message, actionLabel, onAction }) => (
  <div className="text-center py-8">
    <i className={`fas ${icon} text-4xl text-gray-300 mb-4`}></i>
    <p className="text-gray-500">{message}</p>
    {actionLabel && (
      <button
        onClick={onAction}
        className="mt-4 bg-gradient-to-r from-purple-600 to-indigo-700 text-white px-6 py-2 rounded-lg hover:opacity-90 transition duration-300 font-medium"
      >
        {actionLabel}
      </button>
    )}
  </div>
);

export const Spinner = ({ message }) => (
  <div className="text-center py-8">
    <i className="fas fa-spinner fa-spin text-4xl text-purple-600 mb-4"></i>
    <p className="text-gray-500">{message}</p>
  </div>
);

export default EmptyState;
