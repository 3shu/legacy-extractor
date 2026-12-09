import { SetMetadata } from '@nestjs/common';

export const ROLES = 'lx:roles';
export const PUBLICA = 'lx:publica';

/** Exige alguno de estos roles de BD (SESSION_ROLES al iniciar sesión); sin el rol -> 403. */
export const Roles = (...roles: string[]) => SetMetadata(ROLES, roles);

/** Ruta sin sesión (login, salud). Todo lo demás exige sesión. */
export const Publica = () => SetMetadata(PUBLICA, true);
