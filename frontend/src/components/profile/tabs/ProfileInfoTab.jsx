const inputClass =
  'w-full px-4 py-2 border border-gray-300 rounded-lg focus:ring-2 focus:ring-purple-600 focus:border-transparent';

const ReadOnlyField = ({ label, value, type = 'text' }) => (
  <div>
    <label className="block text-sm font-medium text-gray-700 mb-1">{label}</label>
    <input type={type} value={value} className={inputClass} readOnly />
  </div>
);

const ProfileInfoTab = ({ formData, onEdit }) => (
  <div className="p-6">
    <h3 className="text-xl font-bold mb-6">Informations Personnelles</h3>

    <form className="space-y-6">
      <div className="grid grid-cols-1 md:grid-cols-2 gap-6">
        <ReadOnlyField label="Prénom" value={formData.first_name || ''} />
        <ReadOnlyField label="Nom" value={formData.last_name || ''} />
      </div>

      <div className="grid grid-cols-1 md:grid-cols-2 gap-6">
        <ReadOnlyField label="Email" type="email" value={formData.email || 'Non défini'} />
        <ReadOnlyField
          label="Téléphone"
          value={`${formData.country_code || ''} ${formData.phone || 'Non renseigné'}`}
        />
      </div>

      <ReadOnlyField label="Localisation" value={formData.location || 'Non renseignée'} />

      <div className="pt-4">
        <button
          type="button"
          onClick={onEdit}
          className="bg-gradient-to-r from-purple-600 to-indigo-700 text-white px-6 py-2 rounded-lg hover:opacity-90 transition duration-300 font-medium"
        >
          Modifier les informations
        </button>
      </div>
    </form>
  </div>
);

export default ProfileInfoTab;
