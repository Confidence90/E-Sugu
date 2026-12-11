export const ALL = 'Tous';

const pill = (active) =>
  `px-4 py-2 rounded-full text-sm font-medium transition-all ${
    active ? 'bg-blue-600 text-white shadow-md' : 'text-gray-600 hover:text-blue-600 hover:bg-blue-50'
  }`;

const SubcategoryFilter = ({ subcategories, selected, onSelect }) => {
  if (subcategories.length === 0) return null;

  return (
    <div className="flex justify-center mb-12">
      <div className="inline-flex bg-white rounded-full shadow-sm p-1 border border-gray-200">
        <button onClick={() => onSelect(ALL)} className={pill(selected === ALL)}>
          {ALL}
        </button>
        {subcategories.map((sub) => (
          <button key={sub.id} onClick={() => onSelect(sub.name)} className={pill(selected === sub.name)}>
            {sub.name}
          </button>
        ))}
      </div>
    </div>
  );
};

export default SubcategoryFilter;
