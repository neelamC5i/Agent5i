import React from 'react';
import { 
  User,
  Mail, 
  CheckCircle, 
  Calendar, 
  ShieldOff, 
  ShieldCheck 
} from 'lucide-react';
import { user } from '../../../types/profile';

interface UserInfoCardProps {
  userinfo?: user | null;
}

const UserInfoCard: React.FC<UserInfoCardProps> = ({ userinfo }) => {
  if (!userinfo) {
    return (
      <div className="bg-white shadow-md rounded-lg p-6 text-center">
        <div className="animate-pulse text-gray-500 text-xl">
          Loading User Information...
        </div>
      </div>
    );
  }

  // Format the date
  const formattedDate = new Date(userinfo.date_joined).toLocaleDateString('en-US', {
    year: 'numeric',
    month: 'long',
    day: 'numeric'
  });

  return (
    <div className="shadow-md rounded-lg p-6 mb-6">
      
      
      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-4">
        <div className="bg-primary-foreground rounded-lg p-4 text-center shadow">
          <div className="flex justify-center mb-3">
            <User className="w-8 h-8 text-blue-500" />
          </div>
          <h3 className="text-lg font-medium">Username</h3>
          <p className="text-xl font-bold text-primary mt-2">
            {userinfo.username}
          </p>
        </div>

        <div className="bg-primary-foreground rounded-lg p-4 text-center shadow">
          <div className="flex justify-center mb-3">
            <Mail className="w-8 h-8 text-green-500" />
          </div>
          <h3 className="text-lg font-medium">Email</h3>
          <p className="text-xl font-bold text-primary mt-2">
            {userinfo.email}
          </p>
        </div>

        <div className="bg-primary-foreground rounded-lg p-4 text-center shadow">
          <div className="flex justify-center mb-3">
          <User className="w-8 h-8 text-green-500" />
          </div>
          <h3 className="text-lg font-medium">Name</h3>
          <p className="text-xl font-bold text-primary mt-2">
            {userinfo.first_name} {userinfo.last_name}
          </p>
        </div>

        <div className="bg-primary-foreground rounded-lg p-4 text-center shadow">
          <div className="flex justify-center mb-3">
            <CheckCircle className="w-8 h-8 text-teal-500" />
          </div>
          <h3 className="text-lg font-medium">Status</h3>
          <p className={`text-xl font-bold mt-2 ${userinfo.is_active ? 'text-green-600' : 'text-red-600'}`}>
            {userinfo.is_active ? 'Active' : 'Inactive'}
          </p>
        </div>

        <div className="bg-primary-foreground rounded-lg p-4 text-center shadow">
          <div className="flex justify-center mb-3">
            <Calendar className="w-8 h-8 text-orange-500" />
          </div>
          <h3 className="text-lg font-medium">Account Created</h3>
          <p className="text-xl font-bold text-primary mt-2">
            {formattedDate}
          </p>
        </div>

        <div className="bg-primary-foreground rounded-lg p-4 text-center shadow">
          <div className="flex justify-center mb-3">
            {userinfo.is_staff ? (
              <ShieldCheck className="w-8 h-8 text-blue-600" />
            ) : (
              <ShieldOff className="w-8 h-8 text-gray-500" />
            )}
          </div>
          <h3 className="text-lg font-medium">Staff Status</h3>
          <p className="text-xl font-bold text-primary mt-2">
            {userinfo.is_staff ? 'Staff' : 'Non-Staff'}
          </p>
        </div>
      </div>
    </div>
  );
};

export default UserInfoCard;