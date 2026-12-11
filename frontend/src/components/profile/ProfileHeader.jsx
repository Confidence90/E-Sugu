const ProfileHeader = () => (
  <header className="bg-gradient-to-r from-purple-600 to-indigo-700 text-white shadow-lg">
    <div className="container mx-auto px-4 py-4 flex justify-between items-center">
      <div className="flex items-center space-x-2">
        <i className="fas fa-shopping-bag text-2xl"></i>
        <span className="text-xl font-bold">E-Sugu</span>
      </div>
      <nav className="hidden md:flex space-x-6">
        <a href="/" className="hover:text-gray-200">
          Accueil
        </a>
        <a href="#" className="hover:text-gray-200">
          Boutique
        </a>
        <a href="#" className="hover:text-gray-200">
          Nouveautés
        </a>
        <a href="#" className="hover:text-gray-200">
          Contact
        </a>
      </nav>
      <div className="flex items-center space-x-4">
        <button className="hover:text-gray-200">
          <i className="fas fa-search"></i>
        </button>
        <button className="hover:text-gray-200">
          <i className="fas fa-heart"></i>
        </button>
        <button className="hover:text-gray-200 relative">
          <i className="fas fa-shopping-cart"></i>
          <span className="absolute -top-2 -right-2 bg-red-500 text-white text-xs rounded-full h-5 w-5 flex items-center justify-center">
            3
          </span>
        </button>
        <button className="md:hidden">
          <i className="fas fa-bars"></i>
        </button>
      </div>
    </div>
  </header>
);

export default ProfileHeader;
