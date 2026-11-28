// Shared 3-dot action menu with menu-native delete confirmation.
// Usage:
//   1) Declarative HTML: render `more_button(..., edit_url=..., delete_url=..., confirm_target=...)`
//   2) Custom JS items:  `ActionMenu.toggle(buttonEl, [{ label, action, href, onSelect, danger, confirmTarget, confirmNote, confirmText, deleteAction }])`

const menuEl = document.createElement('div');
menuEl.className = 'action-menu';
menuEl.id = 'action-menu';
menuEl.setAttribute('role', 'menu');
menuEl.tabIndex = -1;
menuEl.hidden = true;
menuEl.innerHTML = `
    <div id="action-menu-items"></div>
    <div class="action-confirm" id="action-confirm" hidden>
        <div class="action-confirm-header" id="action-confirm-text"></div>
        <div class="action-menu-sep" role="separator"></div>
        <form method="post" id="action-confirm-form">
            <button type="submit" role="menuitem" class="danger">Confirm delete</button>
        </form>
        <button type="button" role="menuitem" class="confirm-cancel" id="action-confirm-cancel">Cancel</button>
    </div>
`;
document.body.append(menuEl);

const menuItemsEl = document.getElementById('action-menu-items');
const confirmEl = document.getElementById('action-confirm');
const confirmTextEl = document.getElementById('action-confirm-text');
const confirmFormEl = document.getElementById('action-confirm-form');
const confirmCancelEl = document.getElementById('action-confirm-cancel');

let activeTrigger = null;

function positionMenu(triggerEl) {
    const r = triggerEl.getBoundingClientRect();
    const menuRect = menuEl.getBoundingClientRect();
    const left = Math.max(6, Math.min(r.right - menuRect.width, window.innerWidth - menuRect.width - 6));
    const spaceBelow = window.innerHeight - r.bottom;
    const top = spaceBelow < menuRect.height + 8 && r.top > menuRect.height + 8
        ? r.top - menuRect.height - 4
        : Math.max(6, Math.min(r.bottom + 4, window.innerHeight - menuRect.height - 6));
    menuEl.style.left = `${left}px`;
    menuEl.style.top = `${top}px`;
}

function closeMenu() {
    if (menuEl.hidden) return;
    menuEl.hidden = true;
    menuItemsEl.hidden = false;
    confirmEl.hidden = true;
    if (activeTrigger) {
        activeTrigger.setAttribute('aria-expanded', 'false');
        activeTrigger = null;
    }
}

function renderConfirmHeader(item) {
    confirmTextEl.replaceChildren();
    const title = document.createElement('div');
    title.className = 'action-confirm-title';

    if (item.confirmTarget) {
        const strong = document.createElement('strong');
        const label = item.confirmTarget.length > 20
            ? `${item.confirmTarget.slice(0, 19)}…`
            : item.confirmTarget;
        strong.textContent = label;
        title.append('Delete ', strong, '?');
    } else {
        title.textContent = item.confirmText || 'Delete this item?';
    }
    confirmTextEl.append(title);

    if (item.confirmNote) {
        const note = document.createElement('div');
        note.className = 'action-confirm-note';
        note.textContent = item.confirmNote;
        confirmTextEl.append(note);
    }
}

function showConfirm(item, viaKeyboard = false) {
    renderConfirmHeader(item);
    confirmFormEl.action = item.deleteAction;
    menuItemsEl.hidden = true;
    confirmEl.hidden = false;
    if (activeTrigger) positionMenu(activeTrigger);
    if (viaKeyboard) {
        confirmCancelEl.focus();
    } else {
        menuEl.focus();
    }
}

function openMenu(triggerEl, items, viaKeyboard = false) {
    closeMenu();
    activeTrigger = triggerEl;
    triggerEl.setAttribute('aria-expanded', 'true');

    menuItemsEl.replaceChildren();
    items.forEach((item, index) => {
        if (item.danger && index > 0) {
            const sep = document.createElement('div');
            sep.className = 'action-menu-sep';
            sep.setAttribute('role', 'separator');
            menuItemsEl.append(sep);
        }

        const el = document.createElement(item.href ? 'a' : 'button');
        if (item.href) {
            el.href = item.href;
        } else {
            el.type = 'button';
        }
        el.setAttribute('role', 'menuitem');
        if (item.action) el.dataset.menuAction = item.action;
        if (item.danger) el.className = 'danger';
        el.textContent = item.label;

        if (item.deleteAction) {
            el.addEventListener('click', (e) => {
                showConfirm(item, e.detail === 0);
            });
        } else if (item.onSelect) {
            el.addEventListener('click', () => {
                closeMenu();
                item.onSelect();
            });
        }

        menuItemsEl.append(el);
    });

    menuItemsEl.hidden = false;
    confirmEl.hidden = true;
    menuEl.hidden = false;
    positionMenu(triggerEl);

    const firstItem = menuItemsEl.querySelector('[role="menuitem"]');
    if (viaKeyboard && firstItem) {
        firstItem.focus();
    } else {
        menuEl.focus();
    }
}

function toggleMenu(triggerEl, items, viaKeyboard = false) {
    if (!menuEl.hidden && activeTrigger === triggerEl) {
        closeMenu();
    } else {
        openMenu(triggerEl, items, viaKeyboard);
    }
}

menuEl.addEventListener('keydown', (e) => {
    if (e.key === 'Escape') {
        e.preventDefault();
        const trigger = activeTrigger;
        closeMenu();
        if (trigger) trigger.focus();
        return;
    }

    const activeScope = confirmEl.hidden ? menuItemsEl : confirmEl;
    const items = [...activeScope.querySelectorAll('[role="menuitem"]')];
    if (!items.length) return;

    const idx = items.indexOf(document.activeElement);
    if (e.key === 'ArrowDown') {
        e.preventDefault();
        items[idx === -1 ? 0 : (idx + 1) % items.length].focus();
    } else if (e.key === 'ArrowUp') {
        e.preventDefault();
        items[idx === -1 ? items.length - 1 : (idx - 1 + items.length) % items.length].focus();
    }
});

confirmCancelEl.addEventListener('click', closeMenu);

document.addEventListener('click', (e) => {
    const triggerEl = e.target.closest('.more-button[data-edit-url], .more-button[data-delete-url]');
    if (!triggerEl) return;

    const items = [];
    if (triggerEl.dataset.editUrl) {
        items.push({
            label: 'Edit',
            action: 'edit',
            href: triggerEl.dataset.editUrl,
        });
    }
    if (triggerEl.dataset.deleteUrl) {
        items.push({
            label: 'Delete…',
            action: 'delete',
            danger: true,
            confirmTarget: triggerEl.dataset.confirmTarget || '',
            confirmText: triggerEl.dataset.confirmText || '',
            deleteAction: triggerEl.dataset.deleteUrl,
        });
    }
    toggleMenu(triggerEl, items, e.detail === 0);
});

document.addEventListener('pointerdown', (e) => {
    if (menuEl.hidden) return;
    if (menuEl.contains(e.target) || e.target.closest('.more-button')) return;
    closeMenu();
});

window.addEventListener('resize', closeMenu);
window.addEventListener('scroll', closeMenu, true);

window.ActionMenu = {
    open: openMenu,
    toggle: toggleMenu,
    close: closeMenu,
};
