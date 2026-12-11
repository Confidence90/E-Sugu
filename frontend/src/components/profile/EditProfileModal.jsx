import { useEffect, useMemo } from 'react';
import Modal from 'react-modal';
import { DEFAULT_AVATAR, mediaUrl } from './api';

Modal.setAppElement('#root');

// TODO : liste des indicatifs téléphoniques (vide dans la version d'origine)
const COUNTRY_CHOICES = [];

const inputClass =
  'w-full px-4 py-2 border border-gray-300 rounded-lg focus:ring-2 focus:ring-purple-600 focus:border-transparent';

const Field = ({ label, className, children }) => (
  <div className={className}>
    <label className="block text-sm font-medium text-gray-700 mb-1">{label}</label>
    {children}
  </div>
);

const EditProfileModal = ({ isOpen, onClose, onSubmit, formData, setFormData, file, setFile, user, isLoading }) => {
  const update = (key) => (e) => setFormData({ ...formData, [key]: e.target.value });
  const preview = useMemo(() => (file ? URL.createObjectURL(file) : null), [file]);
  useEffect(() => () => preview && URL.revokeObjectURL(preview), [preview]);

  return (
    <Modal
      isOpen={isOpen}
      onRequestClose={() => !isLoading && onClose()}
      className="bg-white p-6 max-w-lg mx-auto mt-20 rounded-xl shadow-xl outline-none"
      overlayClassName="fixed inset-0 bg-black bg-opacity-30 flex justify-center items-start z-50"
    >
      <h2 className="text-xl font-bold mb-4">Modifier le profil</h2>
      <form onSubmit={onSubmit} className="space-y-4">
        <div className="grid grid-cols-1 md:grid-cols-2 gap-6">
          <Field label="Prénom">
            <input
              type="text"
              value={formData.first_name || ''}
              onChange={update('first_name')}
              className={inputClass}
              disabled={isLoading}
            />
          </Field>
          <Field label="Nom">
            <input
              type="text"
              value={formData.last_name || ''}
              onChange={update('last_name')}
              className={inputClass}
              disabled={isLoading}
            />
          </Field>
        </div>

        <div className="flex space-x-4">
          <Field label="Indicatif" className="w-1/3 relative">
            <select
              value={formData.country_code || '+223'}
              onChange={update('country_code')}
              className={inputClass}
              disabled={isLoading}
            >
              {COUNTRY_CHOICES.map((country) => (
                <option key={country.code} value={country.code}>
                  {country.name}
                </option>
              ))}
            </select>
          </Field>
          <Field label="Téléphone" className="w-2/3 relative">
            <input
              type="tel"
              value={formData.phone || ''}
              onChange={update('phone')}
              className={inputClass}
              disabled={isLoading}
            />
          </Field>
        </div>

        <Field label="Localisation">
          <input
            type="text"
            value={formData.location || ''}
            onChange={update('location')}
            className={inputClass}
            disabled={isLoading}
          />
        </Field>

        <Field label="Photo de profil">
          {preview ? (
            <div className="mb-2 flex flex-col items-center">
              <img src={preview} alt="Preview" className="w-20 h-20 rounded-full object-cover mb-2" />
              <button type="button" onClick={() => setFile(null)} className="text-sm text-red-600 hover:text-red-800">
                Supprimer
              </button>
            </div>
          ) : (
            <div className="mb-2 flex justify-center">
              <img
                src={mediaUrl(user?.avatar)}
                alt="Current"
                className="w-20 h-20 rounded-full object-cover"
                onError={(e) => {
                  e.target.src = DEFAULT_AVATAR;
                }}
              />
            </div>
          )}
          <input
            type="file"
            accept="image/*"
            onChange={(e) => {
              if (e.target.files && e.target.files[0]) setFile(e.target.files[0]);
            }}
            className={`${inputClass} mt-2`}
            disabled={isLoading}
          />
          <p className="text-xs text-gray-500 mt-1">Formats acceptés: JPG, PNG (max 2MB)</p>
        </Field>

        <div className="flex justify-end pt-4 space-x-3">
          <button
            type="button"
            onClick={onClose}
            className="px-4 py-2 border border-gray-300 rounded-lg hover:bg-gray-50 transition"
            disabled={isLoading}
          >
            Annuler
          </button>
          <button
            type="submit"
            className="bg-gradient-to-r from-purple-600 to-indigo-700 text-white px-4 py-2 rounded-lg hover:opacity-90 transition disabled:opacity-50"
            disabled={isLoading}
          >
            {isLoading ? 'Enregistrement...' : 'Enregistrer'}
          </button>
        </div>
      </form>
    </Modal>
  );
};

export default EditProfileModal;
