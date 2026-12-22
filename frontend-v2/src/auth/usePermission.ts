import { Permission, hasPermission } from './permissions';
import { useAuth } from './useAuth';

export function usePermission(permission: Permission): boolean {
  const { user } = useAuth();
  return hasPermission(user?.role, permission);
}
