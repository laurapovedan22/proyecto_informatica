"""Gestión de usuarios (H1.3 / RF-02) y del perfil propio (H1.4 / RF-03)."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass

from ..models import LogCategory, Permission, Role, User, UserCounts
from ..repositories import DuplicateError, UserRepository
from .activity import ActivityLog
from .clock import Clock
from .errors import AuthenticationError, NotFoundError, PermissionDeniedError, ValidationError
from .security import IdGenerator, PasswordHasher, UserInputValidator


@dataclass(frozen=True, slots=True)
class NewUserCredentials:
    """Cuenta recién creada por el administrador junto con su contraseña temporal."""

    user: User
    temporary_password: str


class UserController:
    """Altas, edición, perfiles y estado de las cuentas.

    Jerarquía: cada cuenta con permiso de gestión solo modifica cuentas de rango inferior al
    suyo y solo asigna perfiles inferiores. Los administradores no se pueden modificar entre sí
    ni dar de alta administradores; eso lo hace el superadministrador, cuya cuenta no se
    modifica desde la gestión de usuarios (ver :meth:`Role.can_manage`).
    """

    def __init__(self, users: UserRepository, hasher: PasswordHasher, clock: Clock, activity: ActivityLog) -> None:
        self._activity = activity
        self._users = users
        self._hasher = hasher
        self._clock = clock

    # --- Consultas -------------------------------------------------------------------------

    def list_users(self) -> list[User]:
        """Solicitudes pendientes primero; después, por orden alfabético."""
        return sorted(self._users.list_all(), key=lambda user: (not user.is_pending, user.name.casefold()))

    def counts(self, viewer: User | None = None) -> UserCounts:
        """Contadores del panel.

        Con ``viewer``, ``locked`` cuenta solo las cuentas bloqueadas que ese usuario puede desbloquear.
        """
        users = self._users.list_all()
        return UserCounts(
            total=len(users),
            connected=sum(1 for user in users if user.connected),
            pending=sum(1 for user in users if user.is_pending),
            inactive=sum(1 for user in users if not user.active),
            locked=sum(1 for user in users if user.locked and (viewer is None or viewer.can_manage(user))),
        )

    def get(self, user_id: str) -> User:
        user = self._users.get(user_id)
        if user is None:
            raise NotFoundError('El usuario ya no existe.')
        return user

    # --- Administración (administrador y superadministrador) --------------------------------

    def create(self, name: str, email: str, role: Role, actor: User) -> NewUserCredentials:
        PermissionDeniedError.require(actor, Permission.MANAGE_USERS)
        self._require_assignable(actor, role)
        clean_name = UserInputValidator.name(name)
        clean_email = UserInputValidator.email(email)
        self._ensure_email_available(clean_email)
        password = self._hasher.temporary_password()
        user = User(
            id=IdGenerator.new('usr'),
            name=clean_name,
            email=clean_email,
            password_hash=self._hasher.hash(password),
            role=role,
            created_at=self._clock.now(),
        )

        # El hash tarda: al guardar, en la misma transacción, se comprueba de nuevo el correo y que
        # quien da el alta siga teniendo la cuenta activa, el permiso y rango para asignar el perfil.
        actor_name = actor.name

        def actor_still_allowed(users: list[User]) -> None:
            nonlocal actor_name
            current = next((item for item in users if item.id == actor.id), None)
            latest_actor = self._require_actor(current, Permission.MANAGE_USERS)
            self._require_assignable(latest_actor, role)
            actor_name = latest_actor.name

        try:
            self._users.add(user, check=actor_still_allowed)
        except DuplicateError as error:
            raise ValidationError('Ya existe una cuenta con ese correo electrónico.') from error
        self._activity.record(actor_name, f'Alta de {user.name} como {role.label.lower()}', LogCategory.USERS)
        return NewUserCredentials(user=user, temporary_password=password)

    def update_account(self, user_id: str, name: str, email: str, actor: User) -> User:
        """Corrige el nombre o el correo de otra cuenta (la propia se edita en «Mi perfil»)."""
        clean_name = UserInputValidator.name(name)
        clean_email = UserInputValidator.email(email)
        return self._change_account(user_id, actor, self._profile_change(clean_name, clean_email), 'Edición de cuenta')

    def change_role(self, user_id: str, role: Role, actor: User) -> User:
        """Asigna un perfil; a una solicitud pendiente, aprobarla es asignarle uno.

        Solo el superadministrador asigna o retira el perfil de administrador.
        """
        return self._change_account(
            user_id, actor, lambda current: current if current.role is role else current.with_role(role),
            f'Asignación de perfil {role.label.lower()}', assigns=role,
        )

    def set_active(self, user_id: str, active: bool, actor: User) -> User:
        """Desactiva una cuenta (no podrá iniciar sesión) o la vuelve a activar."""
        return self._change_account(
            user_id, actor, lambda current: current if current.active == active else current.with_active(active),
            'Activación de cuenta' if active else 'Desactivación de cuenta'
        )

    def unlock(self, user_id: str, actor: User) -> User:
        """Desbloquea una cuenta bloqueada por intentos fallidos; su contador vuelve a cero."""
        return self._change_account(
            user_id, actor, lambda current: current.unlocked() if current.locked else current, 'Desbloqueo de cuenta'
        )

    # --- Perfil propio (cualquier usuario) -------------------------------------------------

    def update_profile(self, user_id: str, name: str, email: str, actor: User) -> User:
        clean_name = UserInputValidator.name(name)
        clean_email = UserInputValidator.email(email)
        return self._change_own_account(
            user_id, actor, self._profile_change(clean_name, clean_email), 'Actualización de los datos del perfil',
        )

    def change_password(self, user_id: str, current: str, new: str, confirmation: str, actor: User) -> None:
        self._require_owner(user_id, actor)
        user = self.get(user_id)
        if not self._hasher.verify(current, user.password_hash):
            raise AuthenticationError('La contraseña actual no es correcta.')
        UserInputValidator.new_password(new, confirmation)
        new_hash = self._hasher.hash(new)

        def change(latest: User) -> User:
            # El hash tarda en calcularse: si mientras tanto la cuenta ha cambiado, no se pisa nada.
            if not latest.can_sign_in:
                raise AuthenticationError('Tu cuenta ya no tiene acceso.')
            if latest.password_hash != user.password_hash:
                raise AuthenticationError('La contraseña acaba de cambiar. Vuelve a intentarlo.')
            return latest.with_password_hash(new_hash)

        self._change_own_account(user_id, actor, change, 'Cambio de contraseña')

    # --- Auxiliares -------------------------------------------------------------------------

    @staticmethod
    def _require_owner(user_id: str, actor: User) -> None:
        if user_id != actor.id:
            raise PermissionDeniedError('Solo puedes modificar tu propio perfil.')

    def _change_own_account(self, user_id: str, actor: User, change: Callable[[User], User], action: str) -> User:
        """Comprueba la titularidad y el acceso sobre la cuenta vigente dentro de la transacción."""
        self._require_owner(user_id, actor)

        changed = False

        def checked(current: User) -> User:
            nonlocal changed
            if not current.can_sign_in:
                raise AuthenticationError('Tu cuenta ya no tiene acceso.')
            updated = change(current)
            changed = updated is not current
            return updated

        updated = self._modify(user_id, checked)
        if changed:
            self._activity.record(updated.name, action, LogCategory.USERS)
        return updated

    def _change_account(
        self, user_id: str, actor: User, change: Callable[[User], User], action: str, *, assigns: Role | None = None
    ) -> User:
        """Cambia otra cuenta comprobando, en la misma transacción, que el actor sigue pudiendo hacerlo.

        Con las versiones vigentes de las dos cuentas se exige también la jerarquía: el actor debe
        poder gestionar la cuenta tal y como está ahora y, si ``assigns``, asignar ese perfil.
        """
        PermissionDeniedError.require(actor, Permission.MANAGE_USERS)
        if user_id == actor.id:
            raise ValidationError('No puedes modificar tu propia cuenta desde la gestión de usuarios.')

        changed = False
        actor_name = actor.name

        def checked(current: User) -> User:
            nonlocal changed, actor_name
            latest_actor = self._require_actor(self._users.get(actor.id), Permission.MANAGE_USERS)
            self._require_manageable(latest_actor, current)
            if assigns is not None:
                self._require_assignable(latest_actor, assigns)
            actor_name = latest_actor.name
            updated = change(current)
            changed = updated is not current
            return updated

        updated = self._modify(user_id, checked)
        if changed:
            self._activity.record(actor_name, f'{action}: {updated.name}', LogCategory.USERS)
        return updated

    def _profile_change(self, name: str, email: str) -> Callable[[User], User]:
        def change(user: User) -> User:
            if (name, email) == (user.name, user.email):
                return user
            if email != user.email:
                self._ensure_email_available(email)  # dentro del bloqueo: nadie lo ocupa a la vez
            return user.with_profile(name, email)

        return change

    @staticmethod
    def _require_actor(current: User | None, permission: Permission) -> User:
        """Comprueba al actor tal y como está ahora: puede haber perdido la cuenta o el permiso."""
        if current is None or not current.can_sign_in:
            raise PermissionDeniedError('Tu cuenta ya no tiene acceso.')
        PermissionDeniedError.require(current, permission)
        return current

    @staticmethod
    def _require_manageable(actor: User, target: User) -> None:
        """Los administradores no se modifican entre sí; la cuenta del superadministrador, nadie."""
        if actor.can_manage(target):
            return
        if target.role is Role.SUPERADMIN:
            raise PermissionDeniedError(
                'La cuenta del superadministrador no se puede modificar desde la gestión de usuarios.'
            )
        raise PermissionDeniedError('Solo el superadministrador puede modificar las cuentas de administración.')

    @staticmethod
    def _require_assignable(actor: User, role: Role) -> None:
        """Solo se asignan perfiles inferiores al propio: el de administrador, solo el superadministrador."""
        if actor.role is not None and actor.role.can_manage(role):
            return
        if role is Role.SUPERADMIN:
            raise PermissionDeniedError(
                'El perfil de superadministrador no se puede asignar desde la gestión de usuarios.'
            )
        raise PermissionDeniedError('Solo el superadministrador puede asignar el perfil de administrador.')

    def _modify(self, user_id: str, change: Callable[[User], User]) -> User:
        """Aplica ``change`` a la versión actual de la cuenta (ver :meth:`UserRepository.modify`)."""
        updated = self._users.modify(user_id, change)
        if updated is None:
            raise NotFoundError('El usuario ya no existe.')
        return updated

    def _ensure_email_available(self, email: str) -> None:
        if self._users.find_by_email(email) is not None:
            raise ValidationError('Ya existe una cuenta con ese correo electrónico.')
