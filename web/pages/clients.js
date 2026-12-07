/**
 * Lending Pro Freeware — Clients Page
 */
const ClientsPage = {
    currentPage: 1,
    searchQuery: '',
    identityDraft: { front: null, back: null },
    identityScanning: false,
    identityOcrComplete: false,
    identityAutoDocumentName: false,
    identityClientNameFallback: '',
    identityProfilePortrait: '',
    identityLastResult: null,
    identityAutoFilledFields: new Set(),

    async render() {
        const content = document.getElementById('page-content');
        content.innerHTML = `
            <div class="flex items-center justify-between mb-5">
                <div class="flex items-center gap-3 flex-1 max-w-md">
                    <div class="relative flex-1">
                        <i data-lucide="search" class="w-4 h-4 absolute left-3 top-1/2 -translate-y-1/2 text-gray-400"></i>
                        <input type="text" id="client-search" class="input pl-10" placeholder="Search clients..." 
                               value="${this.searchQuery}" oninput="ClientsPage.onSearch(this.value)">
                    </div>
                </div>
                <button onclick="ClientsPage.showCreateForm()" class="btn btn-primary">
                    <i data-lucide="user-plus" class="w-4 h-4"></i> New Client
                </button>
            </div>
            <div id="clients-table-container">
                ${UI.skeleton(5)}
            </div>
        `;
        lucide.createIcons();
        await this.loadClients();
    },

    async loadClients() {
        const data = await App.api('get_clients', this.searchQuery, 'created_at', 'DESC', this.currentPage, 15);
        const container = document.getElementById('clients-table-container');

        if (data.clients.length === 0) {
            container.innerHTML = UI.emptyState('users', 'No Clients Yet',
                'Start by adding your first borrower to the system.',
                '<button onclick="ClientsPage.showCreateForm()" class="btn btn-primary"><i data-lucide="user-plus" class="w-4 h-4"></i> Add First Client</button>'
            );
            lucide.createIcons();
            return;
        }

        container.innerHTML = `
            <div class="glass-card overflow-hidden">
                <table class="data-table clients-table">
                    <thead>
                        <tr>
                            <th>ID</th>
                            <th>Name</th>
                            <th>Contact</th>
                            <th>Rating</th>
                            <th>Created</th>
                            <th class="text-right">Actions</th>
                        </tr>
                    </thead>
                    <tbody>
                        ${data.clients.map(c => `
                            <tr onclick="App.navigate('client_detail', {id: '${c.id}'})">
                                <td>
                                    <span class="text-xs font-mono font-medium text-blue-600 dark:text-blue-400">${c.id}</span>
                                </td>
                                <td>
                                    <div class="flex items-center gap-3">
                                        <div class="w-8 h-8 rounded-full bg-blue-600 flex items-center justify-center text-white text-xs font-bold flex-shrink-0">
                                            ${c.first_name[0]}${c.last_name[0]}
                                        </div>
                                        <div>
                                            <p class="font-semibold text-sm">${c.first_name} ${c.last_name}</p>
                                            ${c.address ? `<p class="text-xs text-gray-400 dark:text-slate-500 truncate max-w-[200px]">${c.address}</p>` : ''}
                                        </div>
                                    </div>
                                </td>
                                <td><span class="text-sm">${c.contact || '—'}</span></td>
                                <td>${UI.starRating(c.rating)}</td>
                                <td><span class="text-sm text-gray-400 dark:text-slate-500">${UI.formatDate(c.created_at)}</span></td>
                                <td class="text-right">
                                    <button onclick="event.stopPropagation(); ClientsPage.showEditForm('${c.id}')" class="btn btn-sm btn-ghost">
                                        <i data-lucide="edit-2" class="w-4 h-4"></i>
                                    </button>
                                    <button onclick="event.stopPropagation(); ClientsPage.deleteClient('${c.id}')" class="btn btn-sm btn-ghost text-red-500">
                                        <i data-lucide="trash-2" class="w-4 h-4"></i>
                                    </button>
                                </td>
                            </tr>
                        `).join('')}
                    </tbody>
                </table>
            </div>
            ${UI.pagination(data.page, data.total_pages, 'ClientsPage.goToPage')}
        `;
        lucide.createIcons();
    },

    onSearch(val) {
        this.searchQuery = val;
        this.currentPage = 1;
        clearTimeout(this._searchTimer);
        this._searchTimer = setTimeout(() => this.loadClients(), 300);
    },

    goToPage(page) {
        this.currentPage = page;
        this.loadClients();
    },

    async showCreateForm() {
        const allClients = await App.api('get_all_clients_simple');
        const referralOptions = allClients.map(c =>
            `<option value="${c.id}">${c.first_name} ${c.last_name} (${c.id})</option>`
        ).join('');
        this.identityDraft = { front: null, back: null };
        this.identityScanning = false;
        this.identityOcrComplete = false;
        this.identityAutoDocumentName = false;
        this.identityClientNameFallback = '';
        this.identityProfilePortrait = '';
        this.identityLastResult = null;
        this.identityAutoFilledFields = new Set();

        UI.showModal('New Client', `
            <form id="create-client-form" onsubmit="ClientsPage.submitCreate(event)" class="space-y-4">
                <section class="rounded-2xl border border-blue-200 bg-blue-50/70 p-4 dark:border-blue-800/50 dark:bg-blue-950/20">
                    <div class="flex items-start justify-between gap-3 mb-3">
                        <div>
                            <h4 class="text-sm font-semibold text-gray-800 dark:text-white flex items-center gap-2">
                                <i data-lucide="scan-text" class="w-4 h-4 text-blue-600"></i>
                                Scan identity document
                            </h4>
                            <p class="text-xs text-gray-500 dark:text-slate-400 mt-1">ID cards and passport biometric pages: Auto-rotate, crop and enhance locally. Review every field before saving.</p>
                        </div>
                        <span class="text-[10px] font-semibold uppercase tracking-wide text-emerald-700 bg-emerald-100 px-2 py-1 rounded-full dark:bg-emerald-900/30 dark:text-emerald-300">Offline & private</span>
                    </div>
                    <div class="grid grid-cols-1 sm:grid-cols-2 gap-3">
                        ${['front', 'back'].map(side => `
                            <div class="rounded-xl border border-dashed border-blue-300 bg-white/80 p-3 dark:border-blue-700 dark:bg-slate-900/40">
                                <div class="flex items-center gap-3">
                                    <div class="w-16 h-11 rounded-lg bg-gray-100 dark:bg-slate-800 overflow-hidden flex items-center justify-center flex-shrink-0">
                                        <img id="identity-${side}-preview" class="hidden w-full h-full object-cover" alt="Identity ${side} preview">
                                        <i id="identity-${side}-icon" data-lucide="id-card" class="w-5 h-5 text-gray-400"></i>
                                    </div>
                                    <div class="min-w-0 flex-1">
                                        <p class="text-xs font-semibold capitalize">${side}</p>
                                        <p id="identity-${side}-status" class="text-[11px] text-gray-400 truncate">Not scanned</p>
                                    </div>
                                </div>
                                <div class="grid grid-cols-3 gap-2 mt-3">
                                    <button type="button" class="btn btn-ghost btn-sm" onclick="ClientsPage.captureIdentitySide('${side}')">
                                        <i data-lucide="camera" class="w-3 h-3"></i> Camera
                                    </button>
                                    <button type="button" class="btn btn-ghost btn-sm" onclick="ClientsPage.scanIdentitySide('${side}')">
                                        <i data-lucide="scan-line" class="w-3 h-3"></i> Scanner
                                    </button>
                                    <button type="button" class="btn btn-ghost btn-sm" onclick="document.getElementById('identity-${side}-input').click()">
                                        <i data-lucide="upload" class="w-3 h-3"></i> Image
                                    </button>
                                </div>
                                <input id="identity-${side}-input" type="file" accept="image/png,image/jpeg,image/webp" class="hidden" onchange="ClientsPage.handleIdentityFile(event, '${side}')">
                            </div>
                        `).join('')}
                    </div>
                    <div class="grid grid-cols-1 sm:grid-cols-[1fr_auto] gap-3 items-end mt-3">
                        <label class="text-xs font-medium text-gray-600 dark:text-slate-300">
                            Document name
                            <input name="document_name" class="input mt-1" maxlength="120" placeholder="e.g. Philippine National ID — Juan Miguel Dela Cruz" oninput="ClientsPage.identityAutoDocumentName = false">
                        </label>
                        <button id="identity-ocr-button" type="button" class="btn btn-primary" onclick="ClientsPage.scanIdentityDraft()" disabled>
                            <i data-lucide="scan-text" class="w-4 h-4"></i> Read document
                        </button>
                    </div>
                    <p id="identity-ocr-status" class="text-xs text-gray-500 dark:text-slate-400 mt-2" aria-live="polite">Scan or import at least the front image. Both sides give better results.</p>
                </section>
                <div class="grid grid-cols-2 gap-4">
                    <div>
                        <label class="text-sm font-medium text-gray-600 dark:text-slate-400 mb-1 block">First Name *</label>
                        <input name="first_name" class="input" required placeholder="Juan">
                    </div>
                    <div>
                        <label class="text-sm font-medium text-gray-600 dark:text-slate-400 mb-1 block">Last Name *</label>
                        <input name="last_name" class="input" required placeholder="Dela Cruz">
                    </div>
                </div>
                <div class="grid grid-cols-1 sm:grid-cols-3 gap-4">
                    <div>
                        <label class="text-sm font-medium text-gray-600 dark:text-slate-400 mb-1 block">ID Type</label>
                        <input name="id_type" class="input" placeholder="Passport / PhilID / Visa">
                    </div>
                    <div>
                        <label class="text-sm font-medium text-gray-600 dark:text-slate-400 mb-1 block">ID Number</label>
                        <input name="id_number" class="input" placeholder="Document number">
                    </div>
                    <div>
                        <label class="text-sm font-medium text-gray-600 dark:text-slate-400 mb-1 block">Date of Birth</label>
                        <input name="date_of_birth" type="date" class="input" max="${new Date().toISOString().split('T')[0]}">
                    </div>
                </div>
                <div class="grid grid-cols-2 gap-4">
                    <div>
                        <label class="text-sm font-medium text-gray-600 dark:text-slate-400 mb-1 block">Nationality</label>
                        <input name="nationality" class="input" placeholder="Philippines">
                    </div>
                    <div>
                        <label class="text-sm font-medium text-gray-600 dark:text-slate-400 mb-1 block">ID Expiry Date</label>
                        <input name="id_expiry_date" type="date" class="input">
                    </div>
                </div>
                <div class="grid grid-cols-1 sm:grid-cols-3 gap-4">
                    <div>
                        <label class="text-sm font-medium text-gray-600 dark:text-slate-400 mb-1 block">Employer</label>
                        <input name="employer" class="input" placeholder="Company name">
                    </div>
                    <div>
                        <label class="text-sm font-medium text-gray-600 dark:text-slate-400 mb-1 block">Occupation</label>
                        <input name="occupation" class="input" placeholder="Job title">
                    </div>
                    <div>
                        <label class="text-sm font-medium text-gray-600 dark:text-slate-400 mb-1 block">Gender</label>
                        <select name="gender" class="input select">
                            <option value="">— Not specified —</option>
                            <option value="female">Female</option>
                            <option value="male">Male</option>
                            <option value="non_binary">Non-binary</option>
                            <option value="prefer_not_to_say">Prefer not to say</option>
                        </select>
                    </div>
                </div>
                <div>
                    <label class="text-sm font-medium text-gray-600 dark:text-slate-400 mb-1 block">Address</label>
                    <div class="flex gap-2">
                        <div class="relative flex-1">
                            <input name="address" id="create-address-input" class="input w-full" placeholder="Type to search address…"
                                   oninput="if(ClientsPage._addrCoords) delete ClientsPage._addrCoords['create-address-input']; ClientsPage.searchAddress(this.value, 'create-addr-results', 'create-address-input')" autocomplete="off">
                            <div id="create-addr-results" class="absolute z-50 w-full mt-1 rounded-xl overflow-hidden shadow-xl border border-gray-200 dark:border-slate-600 bg-white dark:bg-slate-800 hidden max-h-48 overflow-y-auto"></div>
                        </div>
                        <button type="button" title="View on map" class="btn btn-ghost btn-icon flex-shrink-0 text-blue-500"
                                onclick="ClientsPage.openMapFromInput('create-address-input')">
                            <i data-lucide="map-pin" class="w-4 h-4"></i>
                        </button>
                    </div>
                    <div class="mt-1.5">
                        <input name="address_detail" class="input text-sm" placeholder="Unit / Floor / Landmark / Additional details…">
                        <p class="text-xs text-gray-400 dark:text-slate-500 mt-0.5">Optional: apartment number, landmark, barangay details, etc.</p>
                    </div>
                </div>
                <div class="grid grid-cols-2 gap-4">
                    <div>
                        <label class="text-sm font-medium text-gray-600 dark:text-slate-400 mb-1 block">Contact Number</label>
                        <input name="contact" type="tel" class="input" placeholder="+41 79 123 45 67">
                    </div>
                    <div>
                        <label class="text-sm font-medium text-gray-600 dark:text-slate-400 mb-1 block">Rating</label>
                        <select name="rating" class="input select">
                            <option value="1">⭐ 1 Star</option>
                            <option value="2">⭐⭐ 2 Stars</option>
                            <option value="3">⭐⭐⭐ 3 Stars</option>
                            <option value="4">⭐⭐⭐⭐ 4 Stars</option>
                            <option value="5" selected>⭐⭐⭐⭐⭐ 5 Stars</option>
                        </select>
                    </div>
                </div>
                <div class="grid grid-cols-2 gap-4">
                    <div>
                        <label class="text-sm font-medium text-gray-600 dark:text-slate-400 mb-1 block">Email</label>
                        <input name="email" type="email" class="input" placeholder="juan@example.com">
                    </div>
                    <div>
                        <label class="text-sm font-medium text-gray-600 dark:text-slate-400 mb-1 block">Monthly Income (${UI.currencyCode()})</label>
                        <input name="monthly_income" type="number" class="input" min="0" step="0.01" inputmode="decimal" placeholder="0">
                    </div>
                </div>
                <div>
                    <label class="text-sm font-medium text-gray-600 dark:text-slate-400 mb-1 block">Referred By</label>
                    <select name="referred_by" class="input select">
                        <option value="">— None —</option>
                        ${referralOptions}
                    </select>
                </div>
                <div>
                    <label class="text-sm font-medium text-gray-600 dark:text-slate-400 mb-1 block">Notes</label>
                    <textarea name="notes" class="input" rows="2" placeholder="Additional notes..."></textarea>
                </div>
                <div class="flex gap-3 justify-end pt-2">
                    <button type="button" onclick="UI.closeModal()" class="btn btn-ghost">Cancel</button>
                    <button id="create-client-submit" type="submit" class="btn btn-primary"><i data-lucide="check" class="w-4 h-4"></i> Create Client</button>
                </div>
            </form>
        `, { width: 'max-w-3xl', onClose: () => {
            ClientsPage.identityDraft = { front: null, back: null };
            ClientsPage.identityProfilePortrait = '';
        } });
        // Activer le clic-outside pour fermer le dropdown adresse
        setTimeout(function () { ClientsPage._setupOutsideClick(); }, 100);
    },

    async submitCreate(e) {
        e.preventDefault();
        const form = e.target;
        const submitButton = document.getElementById('create-client-submit');
        let documents = ['front', 'back']
            .filter(side => this.identityDraft[side]?.data)
            .map(side => ({
                side,
                data: this.identityDraft[side].processedData || this.identityDraft[side].data
            }));
        const documentName = form.document_name?.value?.trim() || '';
        if (documents.length && !documentName) {
            UI.toast('Enter a name for the scanned identity document.', 'warning');
            form.document_name.focus();
            return;
        }
        if (documents.length && !this.identityOcrComplete) {
            const recognized = await this.scanIdentityDraft();
            if (!recognized) {
                UI.toast('The images will be saved, but automatic orientation could not be confirmed.', 'warning');
            }
            documents = ['front', 'back']
                .filter(side => this.identityDraft[side]?.data)
                .map(side => ({
                    side,
                    data: this.identityDraft[side].processedData || this.identityDraft[side].data
                }));
        }
        if (submitButton) submitButton.disabled = true;
        const data = {
            first_name: form.first_name.value,
            last_name: form.last_name.value,
            address: form.address.value,
            address_detail: form.address_detail?.value || '',
            contact: form.contact.value.trim(),
            email: form.email.value || '',
            monthly_income: parseFloat(form.monthly_income.value) || 0,
            id_type: form.id_type?.value || '',
            id_number: form.id_number?.value || '',
            date_of_birth: form.date_of_birth?.value || '',
            id_expiry_date: form.id_expiry_date?.value || '',
            nationality: form.nationality?.value || '',
            employer: form.employer?.value || '',
            occupation: form.occupation?.value || '',
            gender: form.gender?.value || '',
            rating: parseInt(form.rating.value),
            referred_by: form.referred_by.value || null,
            notes: form.notes.value
        };
        const id = await App.api('create_client', data);
        if (!id || id.success === false) {
            UI.toast(id?.error || 'Could not create client.', 'error');
            if (submitButton) submitButton.disabled = false;
            return;
        }
        let documentResult = null;
        let analysisResult = null;
        if (documents.length) {
            documentResult = await App.api(
                'save_identity_documents', id, documents, documentName,
                this.identityProfilePortrait || ''
            );
            if (documentResult?.success !== false) {
                analysisResult = await App.api('analyze_all_client_documents', id);
            }
        }
        UI.closeModal();
        if (documentResult?.success === false) {
            UI.toast(`Client ${id} created, but the identity images could not be saved: ${documentResult.error}`, 'warning');
            App.navigate('client_detail', { id });
            return;
        }
        UI.toast(
            documents.length
                ? ((analysisResult?.issues || []).length
                    ? `Client ${id} created; ${(analysisResult.issues || []).length} document consistency item${analysisResult.issues.length === 1 ? '' : 's'} require review.`
                    : `Client ${id} created with ${documents.length} identity image${documents.length > 1 ? 's' : ''}, checked locally${documentResult?.profile_photo_created ? ', and the detected portrait was set as profile photo' : documentResult?.profile_photo_updated ? ', and the previous scanned portrait was refreshed' : ''}.`)
                : `Client ${id} created successfully!`,
            (analysisResult?.issues || []).length ? 'warning' : 'success'
        );
        if (documents.length) App.navigate('client_detail', { id });
        else if (App.currentPage === 'clients') await this.loadClients();
        else App.navigate('clients');
    },

    async handleIdentityFile(event, side) {
        const input = event.target;
        const file = input.files?.[0];
        input.value = '';
        if (!file) return;
        if (!file.type.startsWith('image/')) {
            UI.toast('Use a PNG, JPEG, or WebP identity image.', 'warning');
            return;
        }
        if (file.size > 15 * 1024 * 1024) {
            UI.toast('Each identity image must be 15 MB or smaller.', 'warning');
            return;
        }
        const data = await new Promise((resolve, reject) => {
            const reader = new FileReader();
            reader.onload = () => resolve(reader.result);
            reader.onerror = () => reject(new Error('Could not read the selected image.'));
            reader.readAsDataURL(file);
        }).catch(error => {
            UI.toast(error.message, 'error');
            return null;
        });
        if (!data) return;
        this.identityDraft[side] = { data, name: file.name };
        this.identityOcrComplete = false;
        this.identityLastResult = null;
        this.updateIdentityDraftUi(side);
        if (this.identityDraft.front && this.identityDraft.back) await this.scanIdentityDraft();
    },

    async captureIdentitySide(side) {
        const status = document.getElementById(`identity-${side}-status`);
        if (status) status.textContent = side === 'front'
            ? 'Opening camera — ID card or passport photo page…'
            : 'Opening camera…';
        const result = await App.api('capture_identity_side_native', side);
        if (!result?.success) {
            if (status) status.textContent = 'Not scanned';
            UI.toast(result?.error || 'Camera capture failed.', 'warning');
            return;
        }
        this.identityDraft[side] = { data: result.data, name: `identity-${side}.png` };
        this.identityOcrComplete = false;
        this.identityLastResult = null;
        this.updateIdentityDraftUi(side);
        if (this.identityDraft.front && this.identityDraft.back) await this.scanIdentityDraft();
    },

    async scanIdentitySide(side) {
        const status = document.getElementById(`identity-${side}-status`);
        if (status) status.textContent = side === 'front'
            ? 'Opening scanner — place the passport photo page…'
            : 'Opening scanner…';
        const result = await App.api('scan_identity_side_physical', side);
        if (result?.cancelled) {
            if (status) status.textContent = 'Not scanned';
            return;
        }
        if (!result?.success) {
            if (status) status.textContent = 'Not scanned';
            UI.toast(result?.error || 'Physical scanner failed.', 'warning');
            return;
        }
        this.identityDraft[side] = {
            data: result.data,
            name: result.name || `scanner-${side}.jpg`
        };
        this.identityOcrComplete = false;
        this.identityLastResult = null;
        this.updateIdentityDraftUi(side);
        if (result.pages_received > 1) {
            UI.toast('Only the first scanned page is used for this identity side. Add visa pages under Documents.', 'info');
        }
        if (this.identityDraft.front && this.identityDraft.back) await this.scanIdentityDraft();
    },

    updateIdentityDraftUi(side) {
        const draft = this.identityDraft[side];
        const preview = document.getElementById(`identity-${side}-preview`);
        const icon = document.getElementById(`identity-${side}-icon`);
        const status = document.getElementById(`identity-${side}-status`);
        if (preview) {
            if (draft) {
                preview.src = draft.processedData || draft.data;
                preview.classList.remove('hidden');
            } else {
                preview.removeAttribute('src');
                preview.classList.add('hidden');
            }
        }
        if (icon) icon.classList.toggle('hidden', Boolean(draft));
        if (status) status.textContent = draft ? (draft.name || `${side} ready`) : 'Not scanned';
        const scanButton = document.getElementById('identity-ocr-button');
        if (scanButton) scanButton.disabled = !this.identityDraft.front || this.identityScanning;
        lucide.createIcons();
    },

    async scanIdentityDraft() {
        if (!this.identityDraft.front || this.identityScanning) return false;
        if (this.identityOcrComplete && this.identityLastResult) return true;
        this.identityScanning = true;
        const button = document.getElementById('identity-ocr-button');
        const status = document.getElementById('identity-ocr-status');
        if (button) button.disabled = true;
        if (status) status.textContent = 'Reading both sides locally…';
        try {
            const result = await App.api(
                'scan_identity_document',
                this.identityDraft.front.data,
                this.identityDraft.back?.data || ''
            );
            if (!result?.success) {
                if (status) status.textContent = result?.error || 'No reliable text was found.';
                UI.toast(result?.error || 'Identity recognition failed.', 'warning');
                return false;
            }
            if (result.side_detection?.single_reassigned && result.normalized_images?.back) {
                const previousFront = this.identityDraft.front;
                this.identityDraft.back = {
                    data: previousFront.data,
                    processedData: result.normalized_images.back,
                    name: previousFront?.name || 'Detected back'
                };
                this.identityDraft.front = null;
            } else {
                if (result.normalized_images?.front && this.identityDraft.front) {
                    this.identityDraft.front.processedData = result.normalized_images.front;
                }
                if (result.normalized_images?.back && this.identityDraft.back) {
                    this.identityDraft.back.processedData = result.normalized_images.back;
                }
            }
            if (result.side_detection?.swapped) {
                const frontName = this.identityDraft.front.name;
                this.identityDraft.front.name = this.identityDraft.back?.name || 'Detected front';
                if (this.identityDraft.back) this.identityDraft.back.name = frontName || 'Detected back';
            }
            this.identityOcrComplete = true;
            this.identityLastResult = result;
            this.identityProfilePortrait = result.profile_portrait || '';
            this.updateIdentityDraftUi('front');
            if (this.identityDraft.back) this.updateIdentityDraftUi('back');
            const form = document.getElementById('create-client-form');
            const fieldMap = {
                first_name: 'first_name', last_name: 'last_name', id_type: 'id_type',
                id_number: 'id_number', date_of_birth: 'date_of_birth',
                id_expiry_date: 'id_expiry_date', nationality: 'nationality',
                gender: 'gender', address: 'address'
            };
            let filled = 0;
            Object.entries(fieldMap).forEach(([ocrField, formField]) => {
                const input = form?.elements?.[formField];
                const value = result.fields?.[ocrField];
                const wasAutoFilled = this.identityAutoFilledFields.has(formField);
                if (!input || !value || (input.value.trim() && !wasAutoFilled)) return;
                input.value = value;
                this.identityAutoFilledFields.add(formField);
                if (!input.dataset.ocrEditListener) {
                    input.dataset.ocrEditListener = '1';
                    input.addEventListener('input', () => {
                        this.identityAutoFilledFields.delete(formField);
                        input.classList.remove('ring-2', 'ring-emerald-400');
                    });
                }
                input.classList.add('ring-2', 'ring-emerald-400');
                filled += 1;
            });
            if (form?.document_name) {
                const recognizedName = [result.fields?.first_name, result.fields?.last_name]
                    .filter(Boolean)
                    .join(' ')
                    .trim() || this.identityClientNameFallback;
                const suggestedDocumentName = [result.document_type || 'Identity document', recognizedName]
                    .filter(Boolean)
                    .join(' — ');
                if (!form.document_name.value.trim() || this.identityAutoDocumentName) {
                    form.document_name.value = suggestedDocumentName;
                    this.identityAutoDocumentName = true;
                }
            }
            const confidence = Math.round((result.confidence || 0) * 100);
            const warningText = (result.warnings || []).join(' ');
            const processed = Object.values(result.image_processing || {});
            const rotations = processed
                .filter(item => item?.rotation_degrees)
                .map(item => `${item.rotation_degrees}°`);
            const processingNotes = [
                processed.some(item => item?.cropped) ? 'Auto-cropped' : '',
                rotations.length ? `Rotated ${rotations.join(' / ')}` : 'Orientation confirmed',
                processed.length ? 'Enhanced' : '',
                result.side_detection?.swapped ? 'Front/back reordered' : ''
            ].filter(Boolean).join(' · ');
            if (status) {
                const portraitNote = this.identityProfilePortrait ? ' · Profile portrait ready' : '';
                status.textContent = `${filled} field${filled === 1 ? '' : 's'} filled · OCR confidence ${confidence}%${portraitNote} · ${processingNotes}. ${warningText}`.trim();
                status.className = `text-xs mt-2 ${warningText ? 'text-amber-700 dark:text-amber-300' : 'text-emerald-700 dark:text-emerald-300'}`;
            }
            const profileSaveButton = document.getElementById('identity-profile-save');
            if (profileSaveButton) profileSaveButton.disabled = false;
            UI.toast(`Identity read locally. ${filled} field${filled === 1 ? '' : 's'} filled — please review.`, 'success');
            return true;
        } finally {
            this.identityScanning = false;
            if (button) button.disabled = !this.identityDraft.front;
        }
    },

    async showEditForm(clientId) {
        const client = await App.api('get_client', clientId);
        const allClients = await App.api('get_all_clients_simple');
        const referralOptions = allClients.filter(c => c.id !== clientId).map(c =>
            `<option value="${c.id}" ${client.referred_by === c.id ? 'selected' : ''}>${c.first_name} ${c.last_name} (${c.id})</option>`
        ).join('');

        UI.showModal('Edit Client', `
            <form onsubmit="ClientsPage.submitEdit(event, '${clientId}')" class="space-y-4">
                <div class="grid grid-cols-2 gap-4">
                    <div>
                        <label class="text-sm font-medium text-gray-600 dark:text-slate-400 mb-1 block">First Name *</label>
                        <input name="first_name" class="input" required value="${client.first_name}">
                    </div>
                    <div>
                        <label class="text-sm font-medium text-gray-600 dark:text-slate-400 mb-1 block">Last Name *</label>
                        <input name="last_name" class="input" required value="${client.last_name}">
                    </div>
                </div>
                <div class="grid grid-cols-1 sm:grid-cols-3 gap-4">
                    <div>
                        <label class="text-sm font-medium text-gray-600 dark:text-slate-400 mb-1 block">ID Type</label>
                        <input name="id_type" class="input" value="${client.id_type || ''}" placeholder="Passport / PhilID / Visa">
                    </div>
                    <div>
                        <label class="text-sm font-medium text-gray-600 dark:text-slate-400 mb-1 block">ID Number</label>
                        <input name="id_number" class="input" value="${client.id_number || ''}" placeholder="Document number">
                    </div>
                    <div>
                        <label class="text-sm font-medium text-gray-600 dark:text-slate-400 mb-1 block">Date of Birth</label>
                        <input name="date_of_birth" type="date" class="input" value="${client.date_of_birth || ''}" max="${new Date().toISOString().split('T')[0]}">
                    </div>
                </div>
                <div class="grid grid-cols-2 gap-4">
                    <div>
                        <label class="text-sm font-medium text-gray-600 dark:text-slate-400 mb-1 block">Nationality</label>
                        <input name="nationality" class="input" value="${client.nationality || ''}" placeholder="Philippines">
                    </div>
                    <div>
                        <label class="text-sm font-medium text-gray-600 dark:text-slate-400 mb-1 block">ID Expiry Date</label>
                        <input name="id_expiry_date" type="date" class="input" value="${client.id_expiry_date || ''}">
                    </div>
                </div>
                <div class="grid grid-cols-1 sm:grid-cols-3 gap-4">
                    <div>
                        <label class="text-sm font-medium text-gray-600 dark:text-slate-400 mb-1 block">Employer</label>
                        <input name="employer" class="input" value="${client.employer || ''}" placeholder="Company name">
                    </div>
                    <div>
                        <label class="text-sm font-medium text-gray-600 dark:text-slate-400 mb-1 block">Occupation</label>
                        <input name="occupation" class="input" value="${client.occupation || ''}" placeholder="Job title">
                    </div>
                    <div>
                        <label class="text-sm font-medium text-gray-600 dark:text-slate-400 mb-1 block">Gender</label>
                        <select name="gender" class="input select">
                            ${[['','— Not specified —'],['female','Female'],['male','Male'],['non_binary','Non-binary'],['prefer_not_to_say','Prefer not to say']].map(([value,label]) => `<option value="${value}" ${client.gender === value ? 'selected' : ''}>${label}</option>`).join('')}
                        </select>
                    </div>
                </div>
                <div>
                    <label class="text-sm font-medium text-gray-600 dark:text-slate-400 mb-1 block">Address</label>
                    <div class="flex gap-2">
                        <div class="relative flex-1">
                            <input name="address" id="edit-address-input" class="input w-full" placeholder="Type to search address…"
                                   value="${client.address || ''}"
                                   oninput="if(ClientsPage._addrCoords) delete ClientsPage._addrCoords['edit-address-input']; ClientsPage.searchAddress(this.value, 'edit-addr-results', 'edit-address-input')" autocomplete="off">
                            <div id="edit-addr-results" class="absolute z-50 w-full mt-1 rounded-xl overflow-hidden shadow-xl border border-gray-200 dark:border-slate-600 bg-white dark:bg-slate-800 hidden max-h-48 overflow-y-auto"></div>
                        </div>
                        <button type="button" title="View on map" class="btn btn-ghost btn-icon flex-shrink-0 text-blue-500"
                                onclick="ClientsPage.openMapFromInput('edit-address-input')">
                            <i data-lucide="map-pin" class="w-4 h-4"></i>
                        </button>
                    </div>
                    <div class="mt-1.5">
                        <input name="address_detail" class="input text-sm" placeholder="Unit / Floor / Landmark / Additional details…" value="${client.address_detail || ''}">
                        <p class="text-xs text-gray-400 dark:text-slate-500 mt-0.5">Optional: apartment number, landmark, barangay details, etc.</p>
                    </div>
                </div>
                <div class="grid grid-cols-2 gap-4">
                    <div>
                        <label class="text-sm font-medium text-gray-600 dark:text-slate-400 mb-1 block">Contact Number</label>
                        <input name="contact" type="tel" class="input" placeholder="+41 79 123 45 67" value="${client.contact || ''}">
                    </div>
                    <div>
                        <label class="text-sm font-medium text-gray-600 dark:text-slate-400 mb-1 block">Rating</label>
                        <select name="rating" class="input select">
                            ${[1, 2, 3, 4, 5].map(i => `<option value="${i}" ${client.rating === i ? 'selected' : ''}>${'⭐'.repeat(i)} ${i} Star${i > 1 ? 's' : ''}</option>`).join('')}
                        </select>
                    </div>
                </div>
                <div class="grid grid-cols-2 gap-4">
                    <div>
                        <label class="text-sm font-medium text-gray-600 dark:text-slate-400 mb-1 block">Email</label>
                        <input name="email" type="email" class="input" placeholder="juan@example.com" value="${client.email || ''}">
                    </div>
                    <div>
                        <label class="text-sm font-medium text-gray-600 dark:text-slate-400 mb-1 block">Monthly Income (${UI.currencyCode()})</label>
                        <input name="monthly_income" type="number" class="input" min="0" step="0.01" inputmode="decimal" value="${client.monthly_income || ''}" placeholder="0">
                    </div>
                </div>
                <div>
                    <label class="text-sm font-medium text-gray-600 dark:text-slate-400 mb-1 block">Referred By</label>
                    <select name="referred_by" class="input select">
                        <option value="">— None —</option>
                        ${referralOptions}
                    </select>
                </div>
                <div>
                    <label class="text-sm font-medium text-gray-600 dark:text-slate-400 mb-1 block">Notes</label>
                    <textarea name="notes" class="input" rows="2">${client.notes || ''}</textarea>
                </div>
                <div class="flex gap-3 justify-end pt-2">
                    <button type="button" onclick="UI.closeModal()" class="btn btn-ghost">Cancel</button>
                    <button type="submit" class="btn btn-primary"><i data-lucide="save" class="w-4 h-4"></i> Save Changes</button>
                </div>
            </form>
        `, { width: 'max-w-xl' });
        // Activer le clic-outside pour fermer le dropdown adresse
        setTimeout(function () { ClientsPage._setupOutsideClick(); }, 100);
    },

    async submitEdit(e, clientId) {
        e.preventDefault();
        const form = e.target;
        const data = {
            first_name: form.first_name.value,
            last_name: form.last_name.value,
            address: form.address.value,
            address_detail: form.address_detail?.value || '',
            contact: form.contact.value.trim(),
            email: form.email.value || '',
            monthly_income: parseFloat(form.monthly_income.value) || 0,
            id_type: form.id_type?.value || '',
            id_number: form.id_number?.value || '',
            date_of_birth: form.date_of_birth?.value || '',
            id_expiry_date: form.id_expiry_date?.value || '',
            nationality: form.nationality?.value || '',
            employer: form.employer?.value || '',
            occupation: form.occupation?.value || '',
            gender: form.gender?.value || '',
            rating: parseInt(form.rating.value),
            referred_by: form.referred_by.value || null,
            notes: form.notes.value
        };
        const result = await App.api('update_client', clientId, data);
        if (result?.success === false) {
            UI.toast(result.error || 'Could not update client.', 'error');
            return;
        }
        UI.closeModal();
        UI.toast('Client updated successfully!', 'success');
        this.loadClients();
    },

    deleteClient(clientId) {
        UI.confirm(`Are you sure you want to delete client ${clientId}? This will also delete all their loans and payments.`,
            async () => {
                await App.api('delete_client', clientId);
                UI.toast('Client deleted', 'success');
                ClientsPage.loadClients();
            }
        );
    },

    // ─── Address Autocomplete (OpenStreetMap Nominatim — free, no API key) ─────
    _addrTimer: null,
    _addrCoords: {},  // { inputId -> { lat, lon } }
    _outsideClickBound: null,  // reference au listener de clic-outside

    // Ferme tous les dropdowns d'adresse ouverts
    _closeAllAddrDropdowns() {
        ['create-addr-results', 'edit-addr-results', 'cdetail-addr-results'].forEach(function (id) {
            const el = document.getElementById(id);
            if (el) el.classList.add('hidden');
        });
    },

    // Installe (ou reinstalle) le listener de clic-outside
    _setupOutsideClick() {
        // Retirer l'ancien listener s'il existe
        if (ClientsPage._outsideClickBound) {
            document.removeEventListener('click', ClientsPage._outsideClickBound, true);
        }
        ClientsPage._outsideClickBound = function (e) {
            const addrContainers = [
                document.getElementById('create-addr-results'),
                document.getElementById('edit-addr-results'),
                document.getElementById('cdetail-addr-results'),
                document.getElementById('create-address-input'),
                document.getElementById('edit-address-input'),
                document.getElementById('cdetail-address-input')
            ].filter(Boolean);
            const clickedInsideAddr = addrContainers.some(function (el) { return el.contains(e.target); });
            if (!clickedInsideAddr) {
                ClientsPage._closeAllAddrDropdowns();
            }
        };
        document.addEventListener('click', ClientsPage._outsideClickBound, true);
    },

    searchAddress(query, resultsId, inputId) {
        clearTimeout(this._addrTimer);
        const results = document.getElementById(resultsId);
        if (!results) return;

        if (!query || query.length < 3) {
            results.classList.add('hidden');
            return;
        }

        this._addrTimer = setTimeout(async () => {
            results.innerHTML = '<div class="px-4 py-3 text-xs text-gray-400 dark:text-slate-500 flex items-center gap-2"><div class="w-3 h-3 border border-gray-400 border-t-transparent rounded-full animate-spin"></div> Searching…</div>';
            results.classList.remove('hidden');
            try {
                const url = `https://nominatim.openstreetmap.org/search?` +
                    `q=${encodeURIComponent(query)}&format=json&addressdetails=1&limit=7`;
                const resp = await fetch(url, {
                    headers: { 'Accept-Language': 'en', 'User-Agent': 'Lending-Pro-Freeware/1.0' }
                });
                const places = await resp.json();

                if (!places.length) {
                    results.innerHTML = '<div class="px-4 py-3 text-xs text-gray-400 dark:text-slate-500">No addresses found. Try more details.</div>';
                    return;
                }

                results.innerHTML = '';
                places.forEach(p => {
                    const a = p.address || {};
                    const parts = [
                        a.house_number && a.road ? `${a.house_number} ${a.road}` : (a.road || ''),
                        a.suburb || a.neighbourhood || a.village || a.hamlet || '',
                        a.city || a.town || a.municipality || a.county || '',
                        a.state || ''
                    ].filter(Boolean);
                    const label = parts.length ? parts.join(', ') : p.display_name.split(',').slice(0, 3).join(',');

                    const item = document.createElement('div');
                    item.className = 'px-4 py-2.5 cursor-pointer hover:bg-blue-50 dark:hover:bg-slate-700 transition border-b border-gray-100 dark:border-slate-700/50 last:border-0';
                    item.setAttribute('data-label', label);
                    item.setAttribute('data-lat', p.lat);
                    item.setAttribute('data-lon', p.lon);
                    item.setAttribute('data-input', inputId);
                    item.setAttribute('data-results', resultsId);
                    item.innerHTML = `
                        <p class="font-medium text-sm text-gray-800 dark:text-white">${label}</p>
                        <p class="text-xs text-gray-400 dark:text-slate-500 truncate">${p.display_name}</p>
                    `;
                    item.addEventListener('click', (e) => {
                        const el = e.currentTarget;
                        ClientsPage._pickAddress(
                            el.getAttribute('data-input'),
                            el.getAttribute('data-results'),
                            el.getAttribute('data-label'),
                            el.getAttribute('data-lat'),
                            el.getAttribute('data-lon')
                        );
                    });
                    results.appendChild(item);
                });

            } catch (err) {
                results.innerHTML = '<div class="px-4 py-3 text-xs text-red-400">Could not reach OpenStreetMap. Check your internet connection.</div>';
            }
        }, 450);
    },

    _pickAddress(inputId, resultsId, label, lat, lon) {
        // IMPORTANT: annuler le timer en cours pour eviter que la liste re-apparaisse
        clearTimeout(ClientsPage._addrTimer);
        const input = document.getElementById(inputId);
        const results = document.getElementById(resultsId);
        if (input) input.value = label;
        if (results) results.classList.add('hidden');
        // Store coords for map button
        if (!ClientsPage._addrCoords) ClientsPage._addrCoords = {};
        ClientsPage._addrCoords[inputId] = { lat: parseFloat(lat), lon: parseFloat(lon), label };
        if (typeof SoundEngine !== 'undefined') SoundEngine.click();
    },

    // Legacy alias kept for client_detail.js which still calls selectAddress
    selectAddress(resultsId, label) {
        const inputId = resultsId === 'create-addr-results' ? 'create-address-input'
            : resultsId === 'edit-addr-results' ? 'edit-address-input'
                : 'cdetail-address-input';
        ClientsPage._pickAddress(inputId, resultsId, label, null, null);
    },

    openMapFromInput(inputId) {
        const input = document.getElementById(inputId);
        const address = input ? input.value.trim() : '';
        if (!address) { UI.toast('Please enter or select an address first.', 'warning'); return; }

        // Fermer le dropdown avant d'ouvrir la carte
        clearTimeout(ClientsPage._addrTimer);
        ClientsPage._closeAllAddrDropdowns();

        const coords = ClientsPage._addrCoords && ClientsPage._addrCoords[inputId];
        if (coords && coords.lat) {
            // On a deja des coords stockees (selection depuis dropdown ou drag precedent)
            UI.showMapModal(address, coords.lat, coords.lon, inputId);
        } else {
            // Pas de coords : geocoder le texte saisi
            UI.toast('Locating address…', 'info');
            fetch('https://nominatim.openstreetmap.org/search?q=' + encodeURIComponent(address) + '&format=json&limit=1',
                { headers: { 'Accept-Language': 'en', 'User-Agent': 'Lending-Pro-Freeware/1.0' } })
                .then(function (r) { return r.json(); })
                .then(function (results) {
                    if (results.length) {
                        const lat = parseFloat(results[0].lat);
                        const lon = parseFloat(results[0].lon);
                        // Stocker les coords geocodees
                        if (!ClientsPage._addrCoords) ClientsPage._addrCoords = {};
                        ClientsPage._addrCoords[inputId] = { lat: lat, lon: lon, label: address };
                        UI.showMapModal(address, lat, lon, inputId);
                    } else {
                        UI.showMapModal(address, null, null, inputId);
                    }
                })
                .catch(function () { UI.showMapModal(address, null, null, inputId); });
        }
    },

    // Called from client profile view (no input field — just an address string)
    openMapForAddress(address) {
        if (!address) return;
        UI.toast('Locating on map…', 'info');
        fetch(`https://nominatim.openstreetmap.org/search?q=${encodeURIComponent(address)}&format=json&limit=1`,
            { headers: { 'Accept-Language': 'en', 'User-Agent': 'Lending-Pro-Freeware/1.0' } })
            .then(r => r.json())
            .then(results => {
                if (results.length) {
                    UI.showMapModal(address, parseFloat(results[0].lat), parseFloat(results[0].lon));
                } else {
                    UI.showMapModal(address, null, null);
                }
            })
            .catch(() => UI.showMapModal(address, null, null));
    }
};
