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
        <div class="action-move-error" id="action-confirm-error" hidden></div>
        <button type="button" role="menuitem" class="confirm-cancel" id="action-confirm-cancel">Cancel</button>
    </div>
    <div class="action-move" id="action-move" hidden>
        <div class="action-confirm-header" id="action-move-header"></div>
        <div class="action-menu-sep" role="separator"></div>
        <div class="action-move-list" id="action-move-list"></div>
        <div class="action-move-error" id="action-move-error" hidden></div>
        <button type="button" role="menuitem" class="confirm-cancel" id="action-move-cancel">Cancel</button>
    </div>
`;
document.body.append(menuEl);

const menuItemsEl = document.getElementById('action-menu-items');
const confirmEl = document.getElementById('action-confirm');
const confirmTextEl = document.getElementById('action-confirm-text');
const confirmFormEl = document.getElementById('action-confirm-form');
const confirmErrorEl = document.getElementById('action-confirm-error');
const confirmCancelEl = document.getElementById('action-confirm-cancel');
const moveEl = document.getElementById('action-move');
const moveHeaderEl = document.getElementById('action-move-header');
const moveListEl = document.getElementById('action-move-list');
const moveErrorEl = document.getElementById('action-move-error');
const moveCancelEl = document.getElementById('action-move-cancel');

let activeTrigger = null;
let pendingDeleteRefIds = null;

function positionMenu(triggerEl) {
    const r = triggerEl.getBoundingClientRect();
    const menuRect = menuEl.getBoundingClientRect();
    const left = Math.max(6, Math.min(r.right - menuRect.width, window.innerWidth - menuRect.width - 6));
    const spaceBelow = window.innerHeight - r.bottom;
    const top = spaceBelow < menuRect.height + 8 && r.top > menuRect.height + 8
        ? r.top - menuRect.height - 4
        : Math.max(6, Math.min(r.bottom + 4, window.innerHeight - menuRect.height - 6));
    menuEl.style.left = `${Math.round(left)}px`;
    menuEl.style.top = `${Math.round(top)}px`;
}

function closeMenu() {
    if (menuEl.hidden) return;
    menuEl.hidden = true;
    menuEl.classList.remove('is-move');
    menuItemsEl.hidden = false;
    confirmEl.hidden = true;
    confirmErrorEl.hidden = true;
    confirmErrorEl.textContent = '';
    pendingDeleteRefIds = null;
    moveEl.hidden = true;
    moveErrorEl.hidden = true;
    moveErrorEl.textContent = '';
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
    pendingDeleteRefIds = item.deleteRefIds || null;
    confirmFormEl.action = item.deleteAction || '#';
    confirmErrorEl.hidden = true;
    confirmErrorEl.textContent = '';
    menuItemsEl.hidden = true;
    moveEl.hidden = true;
    confirmEl.hidden = false;
    if (activeTrigger) positionMenu(activeTrigger);
    if (viaKeyboard) {
        confirmCancelEl.focus();
    } else {
        menuEl.focus();
    }
}

confirmFormEl.addEventListener('submit', async (e) => {
    if (!pendingDeleteRefIds) return;
    e.preventDefault();

    confirmErrorEl.hidden = true;
    confirmErrorEl.textContent = '';
    const submitBtn = confirmFormEl.querySelector('button[type="submit"]');
    if (submitBtn) submitBtn.disabled = true;

    try {
        const res = await fetch('/references/delete', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ reference_ids: pendingDeleteRefIds }),
        });
        if (res.ok) {
            closeMenu();
            window.location.reload();
            return;
        }
        const data = await res.json().catch(() => ({}));
        confirmErrorEl.textContent = data.error || 'Could not delete references.';
    } catch {
        confirmErrorEl.textContent = 'Could not delete references.';
    }
    if (submitBtn) submitBtn.disabled = false;
    confirmErrorEl.hidden = false;
    if (activeTrigger) positionMenu(activeTrigger);
});

function getMoveFolders(excludeFolderId = null) {
    return [...document.querySelectorAll('#folder-list .folder-row[data-folder-id]')]
        .map((row) => ({
            id: Number(row.dataset.folderId),
            name: row.dataset.folderName || '',
            count: Number(row.dataset.folderCount || 0),
        }))
        .filter((folder) => folder.id !== excludeFolderId);
}

function getTargetReferenceIds(refId) {
    const selectedIds = window.ReferenceSelection?.getSelectedIds?.() || [];
    return selectedIds.includes(refId) ? selectedIds : [refId];
}

function getCommonFolderId(refIds) {
    const folderIds = new Set(
        refIds.map((id) => {
            const el = document.querySelector(`.reference[data-ref-id="${id}"]`);
            return el?.dataset.refFolderId ? Number(el.dataset.refFolderId) : null;
        }),
    );
    return folderIds.size === 1 ? [...folderIds][0] : null;
}

async function moveReferencesToFolder(refIds, targetFolderId) {
    moveErrorEl.hidden = true;
    moveErrorEl.textContent = '';

    const buttons = [...moveListEl.querySelectorAll('button')];
    buttons.forEach((btn) => { btn.disabled = true; });

    try {
        const res = await fetch('/references/move', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({
                reference_ids: refIds,
                target_folder_id: targetFolderId,
            }),
        });
        if (res.ok) {
            closeMenu();
            window.location.reload();
            return;
        }
        const data = await res.json().catch(() => ({}));
        moveErrorEl.textContent = data.error || 'Could not move reference.';
    } catch {
        moveErrorEl.textContent = 'Could not move reference.';
    }
    buttons.forEach((btn) => { btn.disabled = false; });
    moveErrorEl.hidden = false;
    if (activeTrigger) positionMenu(activeTrigger);
}

function showMovePicker(item, viaKeyboard = false) {
    moveHeaderEl.replaceChildren();
    const title = document.createElement('div');
    title.className = 'action-confirm-title';
    const strong = document.createElement('strong');
    strong.textContent = item.refIds.length > 1
        ? `${item.refIds.length} references`
        : (item.moveTarget || 'reference');
    title.append('Move ', strong, ' to');
    moveHeaderEl.append(title);

    moveListEl.replaceChildren();
    moveErrorEl.hidden = true;
    moveErrorEl.textContent = '';

    item.folders.forEach((folder) => {
        const btn = document.createElement('button');
        btn.type = 'button';
        btn.className = 'action-move-folder';
        btn.setAttribute('role', 'menuitem');
        btn.dataset.moveFolderId = folder.id;
        btn.title = folder.name;

        const icon = document.createElement('span');
        icon.setAttribute('aria-hidden', 'true');
        icon.textContent = '📁';

        const name = document.createElement('span');
        name.className = 'action-move-folder-name';
        name.textContent = folder.name;

        const count = document.createElement('span');
        count.className = 'action-move-folder-count';
        count.textContent = `(${folder.count})`;

        btn.append(icon, name, count);
        btn.addEventListener('click', () => moveReferencesToFolder(item.refIds, folder.id));
        moveListEl.append(btn);
    });

    menuEl.classList.add('is-move');
    menuItemsEl.hidden = true;
    confirmEl.hidden = true;
    moveEl.hidden = false;
    if (activeTrigger) positionMenu(activeTrigger);

    const firstFolder = moveListEl.querySelector('[role="menuitem"]:not(:disabled)');
    if (viaKeyboard && firstFolder) {
        firstFolder.focus();
    } else if (viaKeyboard) {
        moveCancelEl.focus();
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
        if (item.disabled) {
            el.disabled = true;
            if (item.title) el.title = item.title;
        }
        el.textContent = item.label;

        if (item.deleteAction) {
            el.addEventListener('click', (e) => {
                showConfirm(item, e.detail === 0);
            });
        } else if (item.moveRef) {
            el.addEventListener('click', (e) => {
                showMovePicker(item, e.detail === 0);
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
    confirmErrorEl.hidden = true;
    confirmErrorEl.textContent = '';
    pendingDeleteRefIds = null;
    moveEl.hidden = true;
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

    const activeScope = [confirmEl, moveEl, menuItemsEl].find((el) => !el.hidden);
    const items = [...activeScope.querySelectorAll('[role="menuitem"]:not(:disabled)')];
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
moveCancelEl.addEventListener('click', closeMenu);

document.addEventListener('click', (e) => {
    const triggerEl = e.target.closest('.more-button[data-edit-url], .more-button[data-delete-url]');
    if (!triggerEl) return;

    const targetRefIds = triggerEl.dataset.refId
        ? getTargetReferenceIds(Number(triggerEl.dataset.refId))
        : [];
    const items = [];
    if (triggerEl.dataset.editUrl) {
        items.push({
            label: 'Edit',
            action: 'edit',
            href: triggerEl.dataset.editUrl,
        });
    }
    if (targetRefIds.length > 0) {
        const folders = getMoveFolders(getCommonFolderId(targetRefIds));
        items.push({
            label: targetRefIds.length > 1 ? `Move ${targetRefIds.length} to…` : 'Move to…',
            action: 'move',
            moveRef: true,
            refIds: targetRefIds,
            folders,
            moveTarget: triggerEl.dataset.confirmTarget || '',
            disabled: folders.length === 0,
            title: folders.length === 0 ? 'Create another folder to move references' : '',
        });
    }
    if (triggerEl.dataset.deleteUrl) {
        const isBulkDelete = targetRefIds.length > 1;
        items.push({
            label: isBulkDelete ? `Delete ${targetRefIds.length}…` : 'Delete…',
            action: 'delete',
            danger: true,
            confirmTarget: isBulkDelete
                ? `${targetRefIds.length} references`
                : (triggerEl.dataset.confirmTarget || ''),
            confirmText: isBulkDelete ? '' : (triggerEl.dataset.confirmText || ''),
            deleteAction: triggerEl.dataset.deleteUrl,
            deleteRefIds: isBulkDelete ? targetRefIds : null,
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
window.addEventListener('scroll', (e) => {
    if (menuEl.contains(e.target)) return;
    closeMenu();
}, true);

window.ActionMenu = {
    open: openMenu,
    toggle: toggleMenu,
    close: closeMenu,
};
