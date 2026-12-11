const navButton = 'px-4 py-2 rounded-lg border border-gray-300 hover:bg-gray-100 disabled:opacity-50 transition';

// Numéros de page visibles : au plus 5, centrés autour de la page courante.
const visiblePages = (currentPage, totalPages) =>
  [...Array(Math.min(5, totalPages))].map((_, i) =>
    currentPage <= 3 ? i + 1 : currentPage >= totalPages - 2 ? totalPages - 4 + i : currentPage - 2 + i,
  );

const Pagination = ({ currentPage, totalPages, onPageChange }) => {
  if (totalPages <= 1) return null;
  const isFirst = currentPage === 1;
  const isLast = currentPage === totalPages;

  return (
    <div className="flex justify-center mt-12">
      <nav className="flex items-center space-x-2">
        <button onClick={() => onPageChange(1)} disabled={isFirst} className={navButton}>
          « Début
        </button>
        <button onClick={() => onPageChange(Math.max(1, currentPage - 1))} disabled={isFirst} className={navButton}>
          Précédent
        </button>

        {visiblePages(currentPage, totalPages).map((page) => (
          <button
            key={page}
            onClick={() => onPageChange(page)}
            className={`px-4 py-2 rounded-lg ${
              currentPage === page ? 'bg-blue-600 text-white shadow-md' : 'border border-gray-300 hover:bg-gray-100'
            } transition`}
          >
            {page}
          </button>
        ))}

        <button
          onClick={() => onPageChange(Math.min(totalPages, currentPage + 1))}
          disabled={isLast}
          className={navButton}
        >
          Suivant
        </button>
        <button onClick={() => onPageChange(totalPages)} disabled={isLast} className={navButton}>
          Fin »
        </button>
      </nav>
    </div>
  );
};

export default Pagination;
