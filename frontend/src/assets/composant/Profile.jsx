import { useEffect, useState } from 'react';
import { useNavigate, useSearchParams } from 'react-router-dom';
import { clearTokens } from '../../components/profile/api';
import useAuthRefresh from '../../components/profile/useAuthRefresh';
import useProfile from '../../components/profile/useProfile';
import useFavorites from '../../components/profile/useFavorites';
import useDiscussions from '../../components/profile/useDiscussions';
import ProfileHeader from '../../components/profile/ProfileHeader';
import ProfileFooter from '../../components/profile/ProfileFooter';
import ProfileSidebar from '../../components/profile/ProfileSidebar';
import ProfileStats from '../../components/profile/ProfileStats';
import ProfileTabs from '../../components/profile/ProfileTabs';
import EditProfileModal from '../../components/profile/EditProfileModal';
import ProfileInfoTab from '../../components/profile/tabs/ProfileInfoTab';
import OrdersTab from '../../components/profile/tabs/OrdersTab';
import WishlistTab from '../../components/profile/tabs/WishlistTab';
import MessagesTab from '../../components/profile/tabs/MessagesTab';
import SettingsTab from '../../components/profile/tabs/SettingsTab';

const VALID_TABS = ['profile', 'orders', 'wishlist', 'settings', 'addresses', 'payments', 'messages'];

/**
 * Espace "Mon compte". Ce composant ne fait qu'assembler :
 * - les données : useProfile, useFavorites, useDiscussions (components/profile)
 * - l'affichage : barre latérale, onglets et un composant par onglet (components/profile/tabs)
 */
const Profile = () => {
  const navigate = useNavigate();
  const [searchParams, setSearchParams] = useSearchParams();
  const [activeTab, setActiveTab] = useState('profile');
  const [isModalOpen, setIsModalOpen] = useState(false);
  const [file, setFile] = useState(null);

  useAuthRefresh(navigate);
  const { user, orders, formData, setFormData, isLoading, updateProfile } = useProfile(navigate);
  const favorites = useFavorites(activeTab);
  const chat = useDiscussions(activeTab);

  // Onglet demandé dans l'URL (?tab=messages)
  useEffect(() => {
    const tab = searchParams.get('tab');
    if (tab && VALID_TABS.includes(tab)) setActiveTab(tab);
  }, [searchParams]);

  const selectTab = (tab) => {
    setActiveTab(tab);
    if (tab === 'messages') setSearchParams({ tab: 'messages' });
  };

  const logout = () => {
    clearTokens();
    navigate('/login');
  };

  const handleUpdate = async (e) => {
    e.preventDefault();
    if (await updateProfile(file)) {
      setIsModalOpen(false);
      setFile(null);
    }
  };

  if (isLoading && !user) {
    return <div className="flex justify-center items-center h-screen">Chargement...</div>;
  }

  const goToShop = () => navigate('/shop');

  return (
    <div className="bg-gray-50 min-h-screen font-sans">
      <ProfileHeader />

      <div className="container mx-auto px-4 py-8">
        <div className="flex flex-col md:flex-row gap-8">
          <div className="w-full md:w-1/4">
            <ProfileSidebar
              user={user}
              activeTab={activeTab}
              onSelectTab={selectTab}
              onEditProfile={() => setIsModalOpen(true)}
              onLogout={logout}
              discussions={chat.discussions}
            />
            <ProfileStats
              orders={orders}
              favoritesCount={favorites.favoriteListings.length}
              discussions={chat.discussions}
            />
          </div>

          <div className="w-full md:w-3/4">
            <div className="bg-white rounded-xl shadow-md overflow-hidden">
              <ProfileTabs activeTab={activeTab} onSelectTab={selectTab} />

              {activeTab === 'profile' && <ProfileInfoTab formData={formData} onEdit={() => setIsModalOpen(true)} />}
              {activeTab === 'orders' && <OrdersTab orders={orders} onBrowse={goToShop} />}
              {activeTab === 'wishlist' && (
                <WishlistTab
                  favorites={favorites.favoriteListings}
                  isLoading={favorites.isLoadingFavorites}
                  onRefresh={favorites.fetchFavoriteListings}
                  onRemove={favorites.removeFavorite}
                  onOpenListing={(id) => navigate(`/listing/${id}`)}
                  onBrowse={goToShop}
                />
              )}
              {activeTab === 'messages' && <MessagesTab chat={chat} user={user} />}
              {activeTab === 'settings' && <SettingsTab onChangePassword={() => navigate('/change-password')} />}
            </div>
          </div>
        </div>
      </div>

      <ProfileFooter />

      <EditProfileModal
        isOpen={isModalOpen}
        onClose={() => setIsModalOpen(false)}
        onSubmit={handleUpdate}
        formData={formData}
        setFormData={setFormData}
        file={file}
        setFile={setFile}
        user={user}
        isLoading={isLoading}
      />

      {/* Styles CSS pour line-clamp */}
      <style>
        {`
          .line-clamp-1 {
            overflow: hidden;
            display: -webkit-box;
            -webkit-box-orient: vertical;
            -webkit-line-clamp: 1;
          }
          .line-clamp-2 {
            overflow: hidden;
            display: -webkit-box;
            -webkit-box-orient: vertical;
            -webkit-line-clamp: 2;
          }
        `}
      </style>
    </div>
  );
};

export default Profile;
