const folderList = document.getElementById('folder-list');
const newFolderButton = document.getElementById('new-folder');

function createFolderEditForm(action, value, placeholder, count = 0) {
    const form = document.createElement('form');
    form.className = 'folder-edit';
    form.method = 'post';
    form.action = action;
    form.autocomplete = 'off';

    const field = document.createElement('div');
    field.className = 'folder-edit-field';

    const icon = document.createElement('span');
    icon.setAttribute('aria-hidden', 'true');
    icon.textContent = '📁';

    const sizer = document.createElement('span');
    sizer.className = 'folder-name-sizer';

    const input = document.createElement('input');
    input.className = 'folder-input';
    input.name = 'folder_name';
    input.maxLength = 100;
    input.autocomplete = 'off';
    if (value) input.value = value;
    if (placeholder) input.placeholder = placeholder;

    const syncWidth = () => {
        sizer.dataset.value = input.value || input.placeholder || '';
    };
    input.addEventListener('input', syncWidth);
    syncWidth();

    sizer.append(input);

    const badge = document.createElement('span');
    badge.className = 'folder-count';
    badge.textContent = `(${count})`;

    field.append(icon, sizer, badge);
    field.addEventListener('mousedown', (e) => {
        if (e.button !== 0 || e.target === input) return;
        e.preventDefault();
        input.focus();
        input.setSelectionRange(input.value.length, input.value.length);
    });

    const submitBtn = document.createElement('button');
    submitBtn.type = 'submit';
    submitBtn.className = 'folder-submit';
    submitBtn.title = 'Save folder';
    submitBtn.setAttribute('aria-label', 'Save folder');
    submitBtn.innerHTML = (
        '<svg width="12" height="12" viewBox="0 0 16 16" fill="none" '
        + 'stroke="currentColor" stroke-width="2" stroke-linecap="round" '
        + 'stroke-linejoin="round" aria-hidden="true">'
        + '<path d="M3.5 8.5L6.5 11.5L12.5 4.5"/></svg>'
    );
    submitBtn.addEventListener('mousedown', (e) => e.preventDefault());

    form.append(field, submitBtn);
    return { form, input };
}

function bindFolderEditDismiss(row, form, input, onCancel, shouldCancelSubmit = null) {
    let done = false;

    function finish() {
        if (done) return false;
        done = true;
        document.removeEventListener('pointerdown', onOutsidePointerDown, true);
        return true;
    }

    function cancel() {
        if (!finish()) return;
        onCancel();
    }

    function onOutsidePointerDown(e) {
        if (row.contains(e.target)) return;
        if (form.id === 'new-folder-form' && newFolderButton.contains(e.target)) {
            e.preventDefault();
            input.focus();
            return;
        }
        cancel();
    }

    form.addEventListener('submit', (e) => {
        if (shouldCancelSubmit && shouldCancelSubmit()) {
            e.preventDefault();
            cancel();
            return;
        }
        finish();
    });

    input.addEventListener('keydown', (e) => {
        if (e.key === 'Escape') {
            e.preventDefault();
            cancel();
        }
    });

    form.addEventListener('focusout', (e) => {
        if (e.relatedTarget && row.contains(e.relatedTarget)) return;
        if (document.activeElement && row.contains(document.activeElement)) return;
        cancel();
    });

    document.addEventListener('pointerdown', onOutsidePointerDown, true);
}

function startNewFolder() {
    window.ActionMenu.close();
    const existing = document.getElementById('new-folder-form');
    if (existing) {
        existing.querySelector('.folder-input').focus();
        return;
    }

    const hint = folderList.querySelector('.folder-hint');
    if (hint) hint.hidden = true;

    const row = document.createElement('li');
    row.className = 'folder-row';

    const { form, input } = createFolderEditForm('/folders', '', 'Project folder');
    form.id = 'new-folder-form';
    input.setAttribute('aria-label', 'New folder name');

    row.append(form);
    folderList.prepend(row);
    folderList.scrollTop = 0;
    input.focus();

    bindFolderEditDismiss(row, form, input, () => {
        row.remove();
        if (hint) hint.hidden = false;
    });
}

function startRenameFolder(folderId) {
    window.ActionMenu.close();
    const row = folderList.querySelector(`.folder-row[data-folder-id="${folderId}"]`);
    if (!row || row.querySelector('.folder-edit')) return;

    const currentName = row.dataset.folderName;
    const count = Number(row.dataset.folderCount || 0);
    const savedHtml = row.innerHTML;

    const { form, input } = createFolderEditForm(
        `/folders/${folderId}/rename`,
        currentName,
        '',
        count,
    );
    input.setAttribute('aria-label', 'Folder name');

    row.replaceChildren(form);
    input.focus();
    input.select();

    bindFolderEditDismiss(
        row,
        form,
        input,
        () => {
            row.innerHTML = savedHtml;
        },
        () => {
            const nextName = input.value.trim();
            return !nextName || nextName === currentName;
        },
    );
}

function folderDeleteNote(count) {
    if (count <= 0) return '';
    const label = count === 1 ? '1 reference' : `${count} references`;
    return `${label} will be deleted`;
}

newFolderButton.addEventListener('click', startNewFolder);

folderList.addEventListener('click', (e) => {
    const moreBtn = e.target.closest('button[data-folder-menu]');
    if (!moreBtn) return;

    const folderId = Number(moreBtn.dataset.folderMenu);
    const row = moreBtn.closest('.folder-row');
    const name = row.dataset.folderName;
    const count = Number(row.dataset.folderCount || 0);

    window.ActionMenu.toggle(moreBtn, [
        {
            label: 'Rename',
            action: 'rename',
            onSelect: () => startRenameFolder(folderId),
        },
        {
            label: 'Delete…',
            action: 'delete',
            danger: true,
            confirmTarget: name,
            confirmNote: folderDeleteNote(count),
            deleteAction: `/folders/${folderId}/delete`,
        },
    ], e.detail === 0);
});

folderList.addEventListener('dblclick', (e) => {
    const row = e.target.closest('.folder-row[data-folder-id]');
    if (!row || e.target.closest('.more-button')) return;
    e.preventDefault();
    startRenameFolder(Number(row.dataset.folderId));
});
