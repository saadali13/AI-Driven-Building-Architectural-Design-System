import React from 'react';
import { Permission } from './permissions';
import { usePermission } from './usePermission';

export const Can: React.FC<{
  permission: Permission;
  fallback?: React.ReactNode;
  children: React.ReactNode;
}> = ({ permission, fallback = null, children }) => {
  const allowed = usePermission(permission);
  return <>{allowed ? children : fallback}</>;
};
