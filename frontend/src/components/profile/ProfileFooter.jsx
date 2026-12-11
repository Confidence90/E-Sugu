const linkClass = 'text-gray-400 hover:text-white';
const SHOP_LINKS = ['Nouveautés', 'Meilleures ventes', 'Soldes', 'Collections', 'Cadeaux'];
const HELP_LINKS = ['FAQ', 'Livraison', 'Retours', 'Paiement sécurisé', 'Contactez-nous'];
const SOCIAL = ['facebook-f', 'twitter', 'instagram', 'pinterest'];

const LinkList = ({ title, links }) => (
  <div>
    <h4 className="font-bold mb-4">{title}</h4>
    <ul className="space-y-2">
      {links.map((label) => (
        <li key={label}>
          <a href="#" className={linkClass}>
            {label}
          </a>
        </li>
      ))}
    </ul>
  </div>
);

const ProfileFooter = () => (
  <footer className="bg-gray-800 text-white py-12 mt-12">
    <div className="container mx-auto px-4">
      <div className="grid grid-cols-1 md:grid-cols-4 gap-8">
        <div>
          <h3 className="text-xl font-bold mb-4">E-Sugu</h3>
          <p className="text-gray-400">
            Votre boutique en ligne préférée pour les dernières tendances et produits de qualité.
          </p>
          <div className="flex space-x-4 mt-4">
            {SOCIAL.map((name) => (
              <a key={name} href="#" className={linkClass}>
                <i className={`fab fa-${name}`}></i>
              </a>
            ))}
          </div>
        </div>
        <LinkList title="Boutique" links={SHOP_LINKS} />
        <LinkList title="Aide" links={HELP_LINKS} />
        <div>
          <h4 className="font-bold mb-4">Newsletter</h4>
          <p className="text-gray-400 mb-4">Abonnez-vous pour recevoir nos offres spéciales et actualités.</p>
          <form className="flex">
            <input
              type="email"
              placeholder="Votre email"
              className="px-4 py-2 rounded-l-lg focus:outline-none text-gray-800 w-full"
            />
            <button
              type="submit"
              className="bg-gradient-to-r from-purple-600 to-indigo-700 px-4 py-2 rounded-r-lg font-medium"
            >
              <i className="fas fa-paper-plane"></i>
            </button>
          </form>
        </div>
      </div>
      <div className="border-t border-gray-700 mt-8 pt-8 text-center text-gray-400">
        <p>© {new Date().getFullYear()} E-Sugu. Tous droits réservés.</p>
      </div>
    </div>
  </footer>
);

export default ProfileFooter;
