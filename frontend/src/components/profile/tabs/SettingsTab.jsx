const Toggle = ({ label, defaultChecked = false }) => (
  <div className="flex items-center justify-between">
    <span>{label}</span>
    <label className="relative inline-flex items-center cursor-pointer">
      <input type="checkbox" className="sr-only peer" defaultChecked={defaultChecked} />
      <div className="w-11 h-6 bg-gray-200 peer-focus:outline-none peer-focus:ring-4 peer-focus:ring-purple-300 rounded-full peer peer-checked:after:translate-x-full peer-checked:after:border-white after:content-[''] after:absolute after:top-[2px] after:left-[2px] after:bg-white after:border-gray-300 after:border after:rounded-full after:h-5 after:w-5 after:transition-all peer-checked:bg-purple-600"></div>
    </label>
  </div>
);

const SettingsTab = ({ onChangePassword }) => (
  <div className="p-6">
    <h3 className="text-xl font-bold mb-6">Paramètres du compte</h3>
    <div className="space-y-6">
      <div className="p-4 border border-gray-200 rounded-lg">
        <h4 className="font-bold mb-2">Sécurité</h4>
        <p className="text-gray-600 mb-4">Gérez votre mot de passe et la sécurité de votre compte</p>
        <button onClick={onChangePassword} className="bg-gray-100 hover:bg-gray-200 px-4 py-2 rounded-lg transition">
          Changer le mot de passe
        </button>
      </div>

      <div className="p-4 border border-gray-200 rounded-lg">
        <h4 className="font-bold mb-2">Notifications</h4>
        <p className="text-gray-600 mb-4">Configurez vos préférences de notification</p>
        <div className="space-y-3">
          <Toggle label="Notifications email" defaultChecked />
          <Toggle label="Notifications SMS" />
        </div>
      </div>

      <div className="p-4 border border-red-200 rounded-lg bg-red-50">
        <h4 className="font-bold mb-2 text-red-700">Zone dangereuse</h4>
        <p className="text-red-600 mb-4">Ces actions sont irréversibles. Soyez certain de votre choix.</p>
        <button className="bg-red-600 hover:bg-red-700 text-white px-4 py-2 rounded-lg transition">
          Supprimer mon compte
        </button>
      </div>
    </div>
  </div>
);

export default SettingsTab;
