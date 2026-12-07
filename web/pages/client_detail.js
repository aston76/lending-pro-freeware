/**
 * Lending Pro Freeware — Client Detail Page
 * Full client profile with photo, DTI, penalties, loans, documents, webcam, signature.
 */
const ClientDetailPage = {
    clientId: null,
    identityProfileSnapshot: null,

    async render(clientId) {
        this.clientId = clientId;
        const content = document.getElementById('page-content');
        const [client, latestAnalysis] = await Promise.all([
            App.api('get_client', clientId),
            App.api('get_latest_document_analysis', clientId)
        ]);

        if (!client) {
            content.innerHTML = UI.emptyState('user-x', 'Client Not Found', 'This client does not exist.');
            return;
        }

        document.getElementById('page-title').textContent = `${client.first_name} ${client.last_name}`;
        document.getElementById('page-subtitle').textContent = client.id;

        const activeLoans = (client.loans || []).filter(l => l.status === 'active');
        const totalDebt = activeLoans.reduce((s, l) => s + (Number(l.total_repayment || (l.principal + l.total_interest)) - (l.total_paid || 0)), 0);
        const monthlyFactor = { daily: 365 / 12, weekly: 52 / 12, biweekly: 26 / 12, monthly: 1 };
        const totalMonthlyPayment = activeLoans.reduce((s, l) => s + ((l.installment_amount || l.monthly_payment || 0) * (monthlyFactor[l.repayment_frequency || 'monthly'] || 1)), 0);
        const income = parseFloat(client.monthly_income || 0);
        const dti = income > 0 ? ((totalMonthlyPayment / income) * 100).toFixed(1) : null;
        const dtiHigh = dti && parseFloat(dti) > 40;
        const age = client.date_of_birth ? Math.max(0, Math.floor((Date.now() - new Date(client.date_of_birth).getTime()) / 31557600000)) : null;
        const safe = UI.escapeHtml;

        const pendingPenalties = (client.penalties || []).filter(p => p.status === 'pending');
        const totalPenalties = pendingPenalties.reduce((s, p) => s + p.amount, 0);

        content.innerHTML = `
            <div class="mb-4 flex items-center justify-between gap-3 flex-wrap">
                <button onclick="App.navigate('clients')" class="btn btn-ghost btn-sm">
                    <i data-lucide="arrow-left" class="w-4 h-4"></i> Back to Clients
                </button>
                <button onclick="ClientDetailPage.openPrintCenter()" class="btn btn-outline btn-sm border-blue-200 text-blue-600 dark:border-blue-900 dark:text-blue-400">
                    <i data-lucide="printer" class="w-4 h-4"></i> Print Client Documents
                </button>
            </div>

            <div class="grid grid-cols-1 xl:grid-cols-3 gap-6">
                <!-- LEFT: Profile Card -->
                <div class="xl:col-span-1 space-y-4">
                    <!-- Profile Photo + Info -->
                    <div class="glass-card p-6 text-center">
                        <!-- Photo -->
                        <div class="relative inline-block mb-4">
                            <div id="profile-photo" class="w-28 h-28 rounded-lg overflow-hidden mx-auto border-4 border-white dark:border-slate-700 shadow-md bg-blue-50 dark:bg-slate-700 flex items-center justify-center">
                                ${client.photo_base64 ?
                `<img src="${client.photo_base64}" class="w-full h-full object-cover" id="profile-img">` :
                `<i data-lucide="user" class="w-12 h-12 text-blue-400 dark:text-slate-400"></i>`
            }
                            </div>
                            <button onclick="ClientDetailPage.takePhoto()" title="Take webcam photo"
                                class="absolute -bottom-1 -right-1 w-8 h-8 rounded-full bg-blue-500 hover:bg-blue-600 text-white flex items-center justify-center shadow-lg transition">
                                <i data-lucide="camera" class="w-4 h-4"></i>
                            </button>
                        </div>

                        <h2 class="text-xl font-bold text-gray-800 dark:text-white">${safe(client.first_name)} ${safe(client.last_name)}</h2>
                        <p class="text-sm text-gray-500 dark:text-slate-400 font-mono">${safe(client.id)}</p>
                        <div class="mt-2">${UI.starRating(client.rating)}</div>

                        ${dti !== null ? `
                        <div class="mt-3 p-3 rounded-xl ${dtiHigh ? 'bg-red-50 dark:bg-red-900/20 border border-red-200 dark:border-red-800/40' : 'bg-green-50 dark:bg-green-900/10'}">
                            <p class="text-xs font-medium ${dtiHigh ? 'text-red-600 dark:text-red-400' : 'text-green-600 dark:text-green-400'}">
                                <i data-lucide="${dtiHigh ? 'alert-triangle' : 'check-circle'}" class="w-3 h-3 inline mr-1"></i>
                                Debt-to-Income: <strong>${dti}%</strong>
                                ${dtiHigh ? ' — HIGH RISK' : ' — Acceptable'}
                            </p>
                            <p class="text-[10px] text-gray-400 dark:text-slate-500 mt-0.5">Monthly payments: ${UI.formatCurrency(totalMonthlyPayment)} / income: ${UI.formatCurrency(income)}</p>
                        </div>
                        ` : ''}

                        ${pendingPenalties.length > 0 ? `
                        <div class="mt-3 p-3 rounded-xl bg-orange-50 dark:bg-orange-900/20 border border-orange-200 dark:border-orange-800/40">
                            <p class="text-xs font-bold text-orange-600 dark:text-orange-400">
                                <i data-lucide="alert-circle" class="w-3 h-3 inline mr-1"></i>
                                ${pendingPenalties.length} Pending Penalt${pendingPenalties.length === 1 ? 'y' : 'ies'}: ${UI.formatCurrency(totalPenalties)}
                            </p>
                        </div>
                        ` : ''}
                    </div>

                    <!-- Contact Info -->
                    <div class="glass-card p-5">
                        <h4 class="font-bold text-gray-800 dark:text-white mb-3 flex items-center gap-2">
                            <i data-lucide="contact" class="w-4 h-4 text-blue-500"></i> Contact & Income
                        </h4>
                        <div class="space-y-2 text-sm">
                            <div class="flex justify-between items-center">
                                <span class="text-gray-500 dark:text-slate-300">Phone</span>
                                <div class="flex items-center gap-1.5">
                                    <span class="font-bold text-gray-800 dark:text-gray-100">${safe(client.contact || '—')}</span>
                                    ${client.contact && client.contact.trim().length > 3 ? `
                                    <button onclick="ClientDetailPage.testPhoneNumber(decodeURIComponent('${encodeURIComponent(client.contact || '')}'))"
                                            class="flex items-center gap-1 px-1.5 py-0.5 rounded-lg bg-blue-50 dark:bg-blue-900/20 text-blue-500 hover:bg-blue-100 dark:hover:bg-blue-900/40 hover:text-blue-600 transition-all duration-150 flex-shrink-0"
                                            title="Send a test SMS to this number">
                                        <i data-lucide="send" class="w-3 h-3"></i>
                                        <span class="text-[10px] font-semibold">Test</span>
                                    </button>` : ''}
                                </div>
                            </div>
                            ${client.email ? `<div class="flex justify-between items-center"><span class="text-gray-500 dark:text-slate-300">Email</span><a href="mailto:${encodeURIComponent(client.email)}" class="font-medium text-blue-600 dark:text-blue-400 hover:underline text-xs truncate max-w-[160px]">${safe(client.email)}</a></div>` : ''}
                            <div class="flex items-start justify-between gap-2">
                                <span class="text-gray-500 dark:text-slate-300 flex-shrink-0">Address</span>
                                <div class="flex items-center gap-1 justify-end">
                                    <span class="font-medium text-right text-xs text-gray-700 dark:text-gray-200">${safe(client.address || '—')}</span>
                                    ${client.address ? `
                                    <button onclick="ClientsPage.openMapForAddress(decodeURIComponent('${encodeURIComponent(client.address || '')}'))"
                                            class="text-blue-500 hover:text-blue-600 flex-shrink-0" title="View on map">
                                        <i data-lucide="map-pin" class="w-3.5 h-3.5"></i>
                                    </button>` : ''}
                                </div>
                            </div>
                            ${client.address_detail ? `<div class="flex justify-between"><span class="text-gray-500 dark:text-slate-300">Details</span><span class="font-medium text-right text-xs text-gray-500 dark:text-gray-400 italic max-w-[160px]">${safe(client.address_detail)}</span></div>` : ''}
                            <div class="flex justify-between">
                                <span class="text-gray-500 dark:text-slate-300">Monthly Income</span>
                                <span class="font-bold ${income === 0 ? 'text-gray-400 dark:text-slate-500' : 'text-gray-800 dark:text-gray-100'}">${income > 0 ? UI.formatCurrency(income) : 'Not set'}</span>
                            </div>
                            ${client.id_type ? `<div class="flex justify-between"><span class="text-gray-500 dark:text-slate-300">ID Type</span><span class="font-medium text-right">${safe(client.id_type)}</span></div>` : ''}
                            ${client.id_number ? `<div class="flex justify-between"><span class="text-gray-500 dark:text-slate-300">ID Number</span><span class="font-medium text-right">${safe(client.id_number)}</span></div>` : ''}
                            ${client.date_of_birth ? `<div class="flex justify-between"><span class="text-gray-500 dark:text-slate-300">Date of Birth</span><span class="font-medium">${UI.formatDate(client.date_of_birth)}${age !== null ? ` (${age})` : ''}</span></div>` : ''}
                            ${client.nationality ? `<div class="flex justify-between"><span class="text-gray-500 dark:text-slate-300">Nationality</span><span class="font-medium text-right">${safe(client.nationality)}</span></div>` : ''}
                            ${client.id_expiry_date ? `<div class="flex justify-between"><span class="text-gray-500 dark:text-slate-300">ID Expiry</span><span class="font-medium">${UI.formatDate(client.id_expiry_date)}</span></div>` : ''}
                            ${client.employer ? `<div class="flex justify-between"><span class="text-gray-500 dark:text-slate-300">Employer</span><span class="font-medium text-right">${safe(client.employer)}</span></div>` : ''}
                            ${client.occupation ? `<div class="flex justify-between"><span class="text-gray-500 dark:text-slate-300">Occupation</span><span class="font-medium text-right">${safe(client.occupation)}</span></div>` : ''}
                            ${client.gender ? `<div class="flex justify-between"><span class="text-gray-500 dark:text-slate-300">Gender</span><span class="font-medium capitalize">${client.gender.replaceAll('_', ' ')}</span></div>` : ''}
                        </div>
                        <button onclick="ClientDetailPage.editClient()" class="btn btn-outline btn-sm w-full mt-3">
                            <i data-lucide="edit-3" class="w-3 h-3"></i> Edit Profile
                        </button>
                    </div>

                    <!-- Notes -->
                    ${client.notes ? `
                    <div class="glass-card p-5">
                        <h4 class="font-bold text-gray-800 dark:text-white mb-2 flex items-center gap-2">
                            <i data-lucide="file-text" class="w-4 h-4 text-purple-500"></i> Notes
                        </h4>
                        <p class="text-sm font-medium text-gray-700 dark:text-gray-200 whitespace-pre-wrap">${safe(client.notes)}</p>
                    </div>` : ''}

                    <!-- Referral -->
                    ${client.referrer || client.referrals?.length > 0 ? `
                    <div class="glass-card p-5">
                        <h4 class="font-bold text-gray-800 dark:text-white mb-3 flex items-center gap-2">
                            <i data-lucide="network" class="w-4 h-4 text-amber-500"></i> Referral Network
                        </h4>
                        ${client.referrer ? `
                            <p class="text-xs text-gray-400 dark:text-slate-500 mb-1">Referred by:</p>
                            <span class="text-sm font-medium text-gray-700 dark:text-gray-200 block mb-2">
                                <i data-lucide="user" class="w-3 h-3 inline mr-1 text-amber-500"></i>
                                ${client.referrer.first_name} ${client.referrer.last_name}
                                <span class="text-xs text-gray-400 dark:text-slate-500 ml-1">#${client.referrer.id}</span>
                            </span>
                        ` : ''}
                        ${client.referrals?.length > 0 ? `
                            <p class="text-xs text-gray-400 dark:text-slate-500 mb-1">Referred ${client.referrals.length} client(s):</p>
                            ${client.referrals.map(r => `
                                <span class="text-sm font-medium text-gray-700 dark:text-gray-200 block">
                                    <i data-lucide="user" class="w-3 h-3 inline mr-1 text-amber-400"></i>
                                    ${r.first_name} ${r.last_name}
                                    <span class="text-xs text-gray-400 dark:text-slate-500 ml-1">#${r.id}</span>
                                </span>
                            `).join('')}
                        ` : ''}
                    </div>` : ''}

                    <!-- Social Media -->
                    ${(() => {
                let sm = [];
                try { sm = JSON.parse(client.social_media || '[]'); } catch (e) { }
                if (!sm || sm.length === 0) return '';
                return `
                        <div class="glass-card p-5">
                            <h4 class="font-bold text-gray-800 dark:text-white mb-3 flex items-center gap-2">
                                <i data-lucide="share-2" class="w-4 h-4 text-pink-500"></i> Social Media
                            </h4>
                            <div class="flex flex-col gap-2">
                                ${sm.map(s => {
                    const net = ClientDetailPage._SOCIAL_NETWORKS.find(n => n.id === s.network);
                    if (!net || !s.handle) return '';
                    const url = net.urlFn(s.handle);
                    return `
                                    <button onclick="ClientDetailPage.openSocialLink('${url.replace(/'/g, "\\'")}')"
                                        class="flex items-center gap-2.5 px-3 py-2 rounded-xl text-left w-full transition hover:scale-[1.02] active:scale-95"
                                        style="background:${net.bg}; color:${net.color};"
                                        title="Ouvrir ${net.label} de ${s.handle}">
                                        <span class="text-base flex-shrink-0">${net.icon}</span>
                                        <div class="min-w-0">
                                            <p class="text-[10px] font-semibold uppercase tracking-wider opacity-75">${net.label}</p>
                                            <p class="text-sm font-bold truncate">${s.handle}</p>
                                        </div>
                                        <i data-lucide="external-link" class="w-3.5 h-3.5 ml-auto opacity-60 flex-shrink-0"></i>
                                    </button>`;
                }).join('')}
                            </div>
                        </div>`;
            })()}

                </div>

                <!-- RIGHT: Loans + Penalties + Documents -->
                <div class="xl:col-span-2 space-y-5">
                    <!-- Loans -->
                    <div class="glass-card p-5">
                        <div class="flex items-center justify-between mb-4 flex-wrap gap-2">
                            <h4 class="font-bold text-gray-800 dark:text-white flex items-center gap-2">
                                <i data-lucide="banknote" class="w-5 h-5 text-green-500"></i> Loans (${(client.loans || []).length})
                            </h4>
                            <div class="flex gap-2 flex-wrap">
                                ${activeLoans.length > 0 ? `
                                    <button onclick="ClientDetailPage.showExtendLoanForm(${activeLoans[0].id})" class="btn btn-outline btn-sm">
                                        <i data-lucide="plus-circle" class="w-3 h-3"></i> Extend Loan
                                    </button>
                                    <button onclick="ClientDetailPage.showRefinanceForm('${client.id}', ${activeLoans[0].id})" class="btn btn-outline btn-sm">
                                        <i data-lucide="refresh-cw" class="w-3 h-3"></i> Refinance
                                    </button>
                                ` : `
                                    <button onclick="UI.toast('This client has no active loan.', 'warning')" class="btn btn-outline btn-sm opacity-50 cursor-not-allowed" style="pointer-events: auto;">
                                        <i data-lucide="refresh-cw" class="w-3 h-3"></i> Refinance
                                    </button>
                                `}
                                <button onclick="LoansPage.showCreateForm('${client.id}')" class="btn btn-success btn-sm">
                                    <i data-lucide="plus" class="w-3 h-3"></i> New Loan
                                </button>
                            </div>
                        </div>
                        ${(client.loans || []).length === 0 ? UI.emptyState('banknote', 'No Loans', 'This client has no loans yet.') : `
                            <div class="space-y-3">
                                ${client.loans.map(l => {
                const totalDue = Number(l.total_repayment || (l.principal + l.total_interest));
                const paid = l.total_paid || 0;
                const pct = totalDue > 0 ? Math.min(100, (paid / totalDue * 100)) : 0;
                return `
                                    <div class="p-3 rounded-xl border border-gray-200/50 dark:border-slate-700/30 hover:bg-blue-50/30 dark:hover:bg-slate-800/30 transition">
                                        <div class="flex items-center justify-between mb-2 flex-wrap gap-1">
                                            <div class="flex items-center gap-2 cursor-pointer flex-1 min-w-0" onclick="App.navigate('loan_detail', {id:${l.id}})">
                                                <span class="font-mono text-xs text-gray-400 dark:text-slate-500">#${l.id}</span>
                                                ${UI.badge(l.status)}
                                                <span class="font-bold text-sm">${UI.formatCurrency(l.principal)}</span>
                                            </div>
                                            ${l.status === 'active' ? `
                                            <button onclick="event.stopPropagation(); ClientDetailPage.showQuickPaymentForm(${l.id}, ${l.installment_amount || l.monthly_payment || 0}, ${Math.max(0, totalDue - paid)})"
                                                class="flex items-center gap-1 px-2.5 py-1 rounded-lg bg-green-500 hover:bg-green-600 active:scale-95 text-white text-xs font-bold transition-all flex-shrink-0 shadow-sm"
                                                title="Record a payment for this loan">
                                                <i data-lucide="plus" class="w-3 h-3"></i> Pay
                                            </button>` : ''}
                                        </div>
                                        <div class="w-full bg-gray-200 dark:bg-slate-700 rounded-full h-1.5 mb-1 cursor-pointer" onclick="App.navigate('loan_detail', {id:${l.id}})">
                                            <div class="h-1.5 rounded-full ${l.status === 'paid' ? 'bg-green-500' : l.status === 'refinanced' ? 'bg-purple-500' : 'bg-blue-500'}" style="width:${pct}%"></div>
                                        </div>
                                        <div class="flex justify-between text-xs text-gray-400 dark:text-slate-500 cursor-pointer" onclick="App.navigate('loan_detail', {id:${l.id}})">
                                            <span>${UI.formatCurrency(paid)} paid</span>
                                            <span>${UI.formatCurrency(l.installment_amount || l.monthly_payment)} / ${(l.repayment_frequency || 'monthly').replace('biweekly', '2 weeks')} • ${l.term_months}mo</span>
                                        </div>
                                        ${l.rollover_amount > 0 ? `<p class="text-xs text-purple-500 dark:text-purple-400 mt-1">↩ Includes ${UI.formatCurrency(l.rollover_amount)} rollover from Loan #${l.original_loan_id}</p>` : ''}
                                    </div>`;
            }).join('')}
                            </div>
                        `}
                    </div>

                    <!-- Penalties -->
                    <div class="glass-card p-5">
                        <div class="flex items-center justify-between mb-4 flex-wrap gap-2">
                            <h4 class="font-bold text-gray-800 dark:text-white flex items-center gap-2">
                                <i data-lucide="alert-circle" class="w-5 h-5 text-orange-500"></i>
                                Penalties ${pendingPenalties.length > 0 ? `<span class="ml-1 px-2 py-0.5 text-xs bg-orange-100 dark:bg-orange-900/30 text-orange-600 dark:text-orange-400 rounded-full">${pendingPenalties.length} pending</span>` : ''}
                            </h4>
                            ${activeLoans.length > 0 ? `
                                <button onclick="ClientDetailPage.addPenalty('${client.id}')" class="btn btn-ghost btn-sm text-orange-500">
                                    <i data-lucide="plus" class="w-3 h-3"></i> Add Penalty
                                </button>
                            ` : ''}
                        </div>
                        ${(client.penalties || []).length === 0 ? `<p class="text-sm text-gray-400 dark:text-slate-500 py-2">No penalties recorded.</p>` : `
                            <div class="space-y-2 max-h-56 overflow-y-auto">
                                ${client.penalties.map(p => `
                                    <div class="flex items-center justify-between p-3 rounded-xl ${p.status === 'pending' ? 'bg-orange-50 dark:bg-orange-900/10 border border-orange-200/50 dark:border-orange-800/30' : 'bg-gray-50 dark:bg-slate-800/30'}">
                                        <div class="min-w-0">
                                            <div class="flex items-center gap-2 flex-wrap">
                                                <span class="font-bold text-sm ${p.status === 'pending' ? 'text-orange-600 dark:text-orange-400' : 'text-gray-400'}">${UI.formatCurrency(p.amount)}</span>
                                                <span class="text-xs px-2 py-0.5 rounded-full ${p.status === 'pending' ? 'bg-orange-100 dark:bg-orange-900/30 text-orange-600 dark:text-orange-400' : p.status === 'waived' ? 'bg-gray-100 dark:bg-slate-700 text-gray-500' : 'bg-green-100 dark:bg-green-900/20 text-green-600 dark:text-green-400'}">${p.status}</span>
                                            </div>
                                            <p class="text-xs text-gray-400 dark:text-slate-500">${p.reason.replace('_', ' ')} • Loan #${p.loan_id} • ${UI.formatDate(p.penalty_date)}</p>
                                            ${p.notes ? `<p class="text-xs text-gray-400 mt-0.5">${p.notes}</p>` : ''}
                                        </div>
                                        ${p.status === 'pending' ? `
                                            <div class="flex gap-1 flex-shrink-0">
                                                <button onclick="ClientDetailPage.updatePenalty(${p.id}, 'paid')" class="btn btn-success btn-sm">Paid</button>
                                                <button onclick="ClientDetailPage.updatePenalty(${p.id}, 'waived')" class="btn btn-ghost btn-sm">Waive</button>
                                            </div>
                                        ` : ''}
                                    </div>
                                `).join('')}
                            </div>
                        `}
                    </div>

                    <!-- Documents & Photos -->
                    <div class="glass-card p-5">
                        <div class="flex items-center justify-between mb-4 flex-wrap gap-2">
                            <h4 class="font-bold text-gray-800 dark:text-white flex items-center gap-2">
                                <i data-lucide="paperclip" class="w-5 h-5 text-blue-500"></i> Documents
                            </h4>
                            <div class="flex gap-2 flex-wrap">
                                <button onclick="ClientDetailPage.scanIdentityDocument()" class="btn btn-primary btn-sm">
                                    <i data-lucide="scan-text" class="w-3 h-3"></i> Scan ID
                                </button>
                                <button onclick="ClientDetailPage.scanDocument()" class="btn btn-ghost btn-sm">
                                    <i data-lucide="scan-line" class="w-3 h-3"></i> Scanner document
                                </button>
                                <button onclick="ClientDetailPage.uploadDocument()" class="btn btn-ghost btn-sm">
                                    <i data-lucide="upload" class="w-3 h-3"></i> Add document
                                </button>
                            </div>
                        </div>
                        ${(client.documents || []).length === 0
                ? `<p class="text-sm text-gray-400 dark:text-slate-500 py-2">No documents uploaded.</p>`
                : `<div class="divide-y divide-gray-200 dark:divide-slate-700 border border-gray-200 dark:border-slate-700 rounded-xl overflow-hidden">
                                ${client.documents.map(d => `
                                    <div data-document-row class="group flex items-center gap-3 p-3 bg-gray-50/70 hover:bg-blue-50/60 dark:bg-slate-800/40 dark:hover:bg-slate-700/60 transition">
                                        <button onclick="App.api('open_file', decodeURIComponent('${encodeURIComponent(d.file_path)}'))" class="min-w-0 flex flex-1 items-center gap-3 text-left rounded-lg focus:outline-none focus:ring-2 focus:ring-blue-500/50" title="Open document">
                                            <span class="w-10 h-10 flex-shrink-0 rounded-lg bg-blue-100 dark:bg-blue-900/30 text-blue-600 dark:text-blue-400 flex items-center justify-center">
                                                <i data-lucide="${d.description === 'photo' || d.description === 'id' ? 'image' : 'file-text'}" class="w-5 h-5"></i>
                                            </span>
                                            <span class="min-w-0 flex-1">
                                                <span data-document-name class="block font-medium text-sm text-gray-800 dark:text-gray-100 break-words [overflow-wrap:anywhere]">${safe(d.description || d.file_type)}</span>
                                                <span class="block text-gray-500 dark:text-slate-400 mt-1 text-[11px] leading-tight">${safe(d.file_type || 'Document')} · ${UI.formatDateTime(d.created_at)}</span>
                                            </span>
                                        </button>
                                        <div class="flex flex-shrink-0 items-center gap-1">
                                            <button onclick="ClientDetailPage.renameDocument(${d.id}, decodeURIComponent('${encodeURIComponent(d.description || d.file_type)}'))" class="p-2 text-blue-600 dark:text-blue-400 rounded-lg hover:bg-blue-100 dark:hover:bg-blue-900/30 focus:outline-none focus:ring-2 focus:ring-blue-500/50" title="Rename document">
                                                <i data-lucide="pencil" class="w-4 h-4"></i>
                                            </button>
                                            <button onclick="ClientDetailPage.deleteDocument(${d.id})" class="p-2 text-red-600 dark:text-red-400 rounded-lg hover:bg-red-100 dark:hover:bg-red-900/30 focus:outline-none focus:ring-2 focus:ring-red-500/50" title="Delete document">
                                                <i data-lucide="trash-2" class="w-4 h-4"></i>
                                            </button>
                                        </div>
                                    </div>
                                `).join('')}
                            </div>`
            }
                    </div>

                    ${this.renderDocumentAnalysisReport(latestAnalysis)}

                    <!-- Digital Signature / Note -->
                    <div class="glass-card p-5">
                        <h4 class="font-bold text-gray-800 dark:text-white mb-3 flex items-center gap-2">
                            <i data-lucide="pen-line" class="w-4 h-4 text-purple-500"></i> Digital Signature / Note
                        </h4>
                        <canvas id="sig-canvas" class="signature-canvas w-full" height="120" style="touch-action: none;"></canvas>
                        <div class="flex gap-2 mt-2">
                            <button onclick="ClientDetailPage.clearSig()" class="btn btn-ghost btn-sm">Clear</button>
                            <button onclick="ClientDetailPage.saveSig()" class="btn btn-primary btn-sm">Save Signature</button>
                        </div>
                    </div>
                </div>
            </div>

            <!-- Hidden file input for document upload -->
            <input type="file" id="doc-upload-input" class="hidden" onchange="ClientDetailPage.handleDocUpload(event)">
        `;

        lucide.createIcons();
        this._initCanvas();
    },

    _initCanvas() {
        const canvas = document.getElementById('sig-canvas');
        if (!canvas) return;
        const ctx = canvas.getContext('2d');
        canvas.width = canvas.offsetWidth;
        let drawing = false;
        const getPos = e => {
            const r = canvas.getBoundingClientRect();
            const src = e.touches ? e.touches[0] : e;
            return [src.clientX - r.left, src.clientY - r.top];
        };
        canvas.onmousedown = canvas.ontouchstart = e => { drawing = true; ctx.beginPath(); const [x, y] = getPos(e); ctx.moveTo(x, y); e.preventDefault(); };
        canvas.onmousemove = canvas.ontouchmove = e => { if (!drawing) return; const [x, y] = getPos(e); ctx.lineTo(x, y); ctx.strokeStyle = '#3b82f6'; ctx.lineWidth = 2; ctx.stroke(); e.preventDefault(); };
        canvas.onmouseup = canvas.ontouchend = () => drawing = false;
    },

    clearSig() {
        const canvas = document.getElementById('sig-canvas');
        if (canvas) canvas.getContext('2d').clearRect(0, 0, canvas.width, canvas.height);
    },

    async saveSig() {
        const canvas = document.getElementById('sig-canvas');
        if (!canvas) return;
        const data = canvas.toDataURL('image/png');
        await App.api('save_signature', this.clientId, data);
        UI.toast('Signature saved!', 'success');
    },

    async takePhoto() {
        UI.toast('Opening camera…', 'info');
        const result = await App.api('capture_photo_native', this.clientId, 'photo', 'Profile Photo (SPACE = Capture, ESC = Cancel)');
        if (result && result.success) {
            UI.toast(result.message || 'Profile photo updated!', 'success');
            this.render(this.clientId);
        } else if (result && result.error && result.error !== 'Capture cancelled by user.') {
            UI.toast('Error: ' + result.error, 'error');
        }
    },

    async captureIdPhoto() {
        UI.toast('Opening camera…', 'info');
        const result = await App.api('capture_photo_native', this.clientId, 'id', 'ID Photo (SPACE = Capture, ESC = Cancel)');
        if (result && result.success) {
            UI.toast(result.message || 'ID photo saved!', 'success');
            this.render(this.clientId);
        } else if (result && result.error && result.error !== 'Capture cancelled by user.') {
            UI.toast('Error: ' + result.error, 'error');
        }
    },

    uploadDocument() {
        document.getElementById('doc-upload-input').click();
    },

    async scanDocument() {
        UI.toast('Opening the physical scanner… Select 300 dpi for documents.', 'info');
        const result = await App.api('scan_client_document_native', this.clientId);
        if (result?.cancelled) return;
        if (!result?.success) {
            UI.toast(result?.error || 'The scanner did not return a document.', 'warning');
            return;
        }
        const issueCount = (result.analysis?.issues || []).length;
        UI.toast(
            issueCount
                ? `${result.count} scanned document(s) saved; ${issueCount} consistency item(s) require review.`
                : `${result.count} scanned document(s) named, saved and analyzed locally.`,
            issueCount ? 'warning' : 'success'
        );
        await this.render(this.clientId);
    },

    async analyzeSavedDocument(documentName) {
        UI.toast(`Document “${documentName}” saved. Running local consistency analysis…`, 'info');
        const analysis = await App.api('analyze_all_client_documents', this.clientId);
        if (analysis?.success === false) {
            UI.toast(`Document saved, but consistency analysis could not finish: ${analysis.error}`, 'warning');
            return;
        }
        const issueCount = (analysis?.issues || []).length;
        UI.toast(
            issueCount
                ? `${issueCount} consistency item${issueCount === 1 ? '' : 's'} require review.`
                : 'Document saved; no explicit mismatch was detected.',
            issueCount ? 'warning' : 'success'
        );
    },

    renderDocumentAnalysisReport(report) {
        if (!report) {
            return `
                <div class="glass-card p-5 border border-dashed border-gray-200 dark:border-slate-700">
                    <div class="flex items-start gap-3">
                        <i data-lucide="file-search" class="w-5 h-5 text-blue-500 mt-0.5"></i>
                        <div>
                            <h4 class="font-bold text-gray-800 dark:text-white">Document consistency</h4>
                            <p class="text-xs text-gray-500 dark:text-slate-400 mt-1">No local consistency report yet. Analyze selected PDFs and images to compare explicit facts with the client profile.</p>
                        </div>
                    </div>
                </div>`;
        }
        const safe = UI.escapeHtml;
        const summary = report.summary || {};
        const reliability = summary.dossier_reliability || {};
        const recommendations = summary.recommendations || [];
        const guidance = summary.conditional_guidance || {};
        const issues = report.issues || [];
        const warnings = report.warnings || [];
        const needsReview = summary.status === 'review_required';
        const badgeClass = needsReview
            ? 'bg-amber-100 text-amber-800 dark:bg-amber-900/30 dark:text-amber-300'
            : 'bg-emerald-100 text-emerald-800 dark:bg-emerald-900/30 dark:text-emerald-300';
        const severityClass = {
            high: 'border-red-200 bg-red-50/70 dark:border-red-900/50 dark:bg-red-950/20',
            medium: 'border-amber-200 bg-amber-50/70 dark:border-amber-900/50 dark:bg-amber-950/20',
            info: 'border-blue-200 bg-blue-50/70 dark:border-blue-900/50 dark:bg-blue-950/20'
        };
        return `
            <div class="glass-card p-5">
                <div class="flex items-start justify-between gap-3 flex-wrap mb-3">
                    <div>
                        <h4 class="font-bold text-gray-800 dark:text-white flex items-center gap-2">
                            <i data-lucide="file-warning" class="w-5 h-5 text-blue-500"></i> Document consistency
                        </h4>
                        <p class="text-[11px] text-gray-500 dark:text-slate-400 mt-1">${safe(summary.documents_analyzed || 0)} document(s) · ${safe(summary.pages_analyzed || 0)} page(s) · ${safe(summary.facts_extracted || 0)} explicit fact(s)</p>
                    </div>
                    <span class="px-2.5 py-1 rounded-full text-[11px] font-bold ${badgeClass}">${needsReview ? 'Review required' : 'No mismatch detected'}</span>
                </div>
                <div class="rounded-xl border border-gray-200 p-3 mb-3 dark:border-slate-700">
                    <div class="flex items-center justify-between gap-3">
                        <div>
                            <p class="text-xs font-semibold text-gray-800 dark:text-white">Documentary reliability</p>
                            <p class="text-[11px] text-gray-500 dark:text-slate-400">${safe(reliability.label || 'Insufficient documentary evidence')}</p>
                        </div>
                        <span class="text-xl font-bold text-blue-600 dark:text-blue-400">${safe(reliability.score ?? 0)}<span class="text-xs text-gray-400">/100</span></span>
                    </div>
                    <div class="h-2 rounded-full bg-gray-200 dark:bg-slate-700 mt-2 overflow-hidden"><div class="h-full rounded-full bg-blue-500" style="width:${Math.max(0, Math.min(100, Number(reliability.score || 0)))}%"></div></div>
                    <details class="mt-2">
                        <summary class="cursor-pointer text-[11px] font-semibold text-blue-600 dark:text-blue-400">How this score is calculated</summary>
                        <div class="mt-2 grid grid-cols-3 gap-2 text-center">
                            <div class="rounded-lg bg-gray-50 p-2 dark:bg-slate-800"><p class="text-sm font-bold">+${safe(reliability.coverage_points || 0)}</p><p class="text-[10px] text-gray-500">Evidence</p></div>
                            <div class="rounded-lg bg-gray-50 p-2 dark:bg-slate-800"><p class="text-sm font-bold">+${safe(reliability.corroboration_points || 0)}</p><p class="text-[10px] text-gray-500">Confirmed</p></div>
                            <div class="rounded-lg bg-gray-50 p-2 dark:bg-slate-800"><p class="text-sm font-bold">−${safe(reliability.deduction_points || 0)}</p><p class="text-[10px] text-gray-500">To review</p></div>
                        </div>
                        <p class="text-[10px] text-gray-400 mt-2">This dynamic score measures documentary evidence and consistency only. It never approves or rejects credit automatically.</p>
                    </details>
                </div>
                <div class="rounded-xl border ${guidance.status === 'verification_hold' ? 'border-red-200 bg-red-50/70 dark:border-red-900/50 dark:bg-red-950/20' : guidance.status === 'conditional_review' ? 'border-amber-200 bg-amber-50/70 dark:border-amber-900/50 dark:bg-amber-950/20' : 'border-gray-200 bg-gray-50/70 dark:border-slate-700 dark:bg-slate-800/40'} p-3 mb-3">
                    <p class="text-xs font-bold text-gray-900 dark:text-white flex items-center gap-1.5"><i data-lucide="badge-check" class="w-3.5 h-3.5"></i> Suggested decision path</p>
                    <p class="text-sm font-semibold mt-1">${safe(guidance.label || 'Manual review')}</p>
                    <p class="text-[11px] text-gray-500 dark:text-slate-400 mt-1">${safe(guidance.reason || 'A lending officer must review this case.')}</p>
                    ${(guidance.conditions || []).length ? `<div class="mt-2 space-y-1">${guidance.conditions.map(condition => `<p class="text-[11px] text-gray-600 dark:text-slate-300">• ${safe(condition)}</p>`).join('')}</div>` : ''}
                    <p class="text-[10px] text-gray-400 mt-2">No approval or loan condition is applied automatically.</p>
                </div>
                ${recommendations.length ? `<div class="rounded-xl border border-blue-200 bg-blue-50/60 p-3 mb-3 dark:border-blue-900/50 dark:bg-blue-950/20">
                    <p class="text-xs font-bold text-blue-900 dark:text-blue-200 flex items-center gap-1.5"><i data-lucide="clipboard-list" class="w-3.5 h-3.5"></i> What to ask the client next</p>
                    <div class="mt-2 space-y-2">${recommendations.slice(0, 4).map(item => `
                        <div class="rounded-lg border border-blue-100 bg-white/80 p-2.5 dark:border-slate-700 dark:bg-slate-800">
                            <div class="flex items-start justify-between gap-2">
                                <p class="text-xs font-semibold text-gray-800 dark:text-white">${safe(item.title)}</p>
                                ${item.potential_points ? `<span class="text-[10px] font-bold text-emerald-600 whitespace-nowrap dark:text-emerald-300">up to +${safe(item.potential_points)}</span>` : ''}
                            </div>
                            <p class="text-[11px] text-gray-600 dark:text-slate-300 mt-1">${safe(item.reason)}</p>
                            <p class="text-[10px] text-blue-700 dark:text-blue-300 mt-1">Examples: ${(item.examples || []).map(safe).join(' · ')}</p>
                        </div>`).join('')}</div>
                    <p class="text-[10px] text-gray-500 mt-2 dark:text-slate-300">The score changes only after the requested evidence is added and verified. Final lending approval remains a human decision.</p>
                </div>` : ''}
                ${issues.length ? `<div class="space-y-2">
                    ${issues.slice(0, 3).map(issue => `
                        <div class="rounded-xl border p-3 ${severityClass[issue.severity] || severityClass.info}">
                            <div class="flex items-center gap-2 mb-1">
                                <span class="text-[10px] font-bold uppercase tracking-wide">${safe(issue.severity)}</span>
                                <p class="text-sm font-semibold text-gray-800 dark:text-white">${safe(issue.title)}</p>
                            </div>
                            <p class="text-xs text-gray-600 dark:text-slate-300">${safe(issue.message)}</p>
                            ${(issue.sources || []).length ? `<div class="mt-2 space-y-1">
                                ${issue.sources.map(source => `<p class="text-[11px] text-gray-500 dark:text-slate-400"><strong>${safe(source.document_name)}</strong> · page ${safe(source.page)} — “${safe(source.excerpt)}”</p>`).join('')}
                            </div>` : ''}
                        </div>`).join('')}
                    ${issues.length > 3 ? `<details class="rounded-xl border border-gray-200 p-3 dark:border-slate-700">
                        <summary class="cursor-pointer text-xs font-semibold text-blue-600 dark:text-blue-400">Show ${issues.length - 3} more item${issues.length - 3 === 1 ? '' : 's'}</summary>
                        <div class="mt-3 space-y-2">${issues.slice(3).map(issue => `
                            <div class="rounded-lg border p-3 ${severityClass[issue.severity] || severityClass.info}">
                                <p class="text-sm font-semibold">${safe(issue.title)}</p>
                                <p class="text-xs mt-1">${safe(issue.message)}</p>
                                ${(issue.sources || []).map(source => `<p class="text-[11px] text-gray-500 mt-1"><strong>${safe(source.document_name)}</strong> · page ${safe(source.page)}</p>`).join('')}
                            </div>`).join('')}</div>
                    </details>` : ''}
                </div>` : `<div class="rounded-xl bg-emerald-50 p-3 text-xs text-emerald-800 dark:bg-emerald-950/20 dark:text-emerald-300">No explicit mismatch was found in the readable content. This is not a document-authenticity guarantee.</div>`}
                ${warnings.length ? `<div class="mt-3 rounded-xl bg-gray-50 p-3 dark:bg-slate-800/50"><p class="text-xs font-semibold mb-1">Analysis notes</p>${warnings.map(warning => `<p class="text-[11px] text-gray-500 dark:text-slate-400">• ${safe(warning)}</p>`).join('')}</div>` : ''}
                <p class="text-[10px] text-gray-400 dark:text-slate-500 mt-3">Local analyzer ${safe(report.analyzer_version)} · ${UI.formatDateTime(report.created_at)}</p>
            </div>`;
    },

    async scanIdentityDocument() {
        const client = await App.api('get_client', this.clientId);
        if (!client) {
            UI.toast('Client not found.', 'error');
            return;
        }
        this.identityProfileSnapshot = client;
        ClientsPage.identityDraft = { front: null, back: null };
        ClientsPage.identityScanning = false;
        ClientsPage.identityOcrComplete = false;
        ClientsPage.identityAutoDocumentName = false;
        ClientsPage.identityProfilePortrait = '';
        ClientsPage.identityLastResult = null;
        ClientsPage.identityAutoFilledFields = new Set();
        ClientsPage.identityClientNameFallback = [client.first_name, client.last_name].filter(Boolean).join(' ').trim();
        const safe = UI.escapeHtml;
        const field = (name, label, value = '', type = 'text') => `
            <label class="text-xs font-medium text-gray-600 dark:text-slate-300">
                ${label}
                <input name="${name}" type="${type}" class="input mt-1" value="${safe(value)}">
            </label>`;

        UI.showModal('Scan identity document', `
            <form id="create-client-form" onsubmit="ClientDetailPage.saveScannedIdentity(event)" class="space-y-4">
                <div class="rounded-xl border border-blue-200 bg-blue-50/70 p-3 text-xs text-blue-800 dark:border-blue-800/50 dark:bg-blue-950/20 dark:text-blue-300">
                    ID cards and passport biometric pages are supported by camera, scanner or image import. OCR stays on this device and only fills empty profile fields; after saving, consistency analysis runs automatically.
                </div>
                <div class="grid grid-cols-1 sm:grid-cols-2 gap-3">
                    ${['front', 'back'].map(side => `
                        <div class="rounded-xl border border-dashed border-blue-300 bg-white/80 p-3 dark:border-blue-700 dark:bg-slate-900/40">
                            <div class="flex items-center gap-3">
                                <div class="w-24 h-16 rounded-lg overflow-hidden bg-gray-100 dark:bg-slate-800 flex items-center justify-center flex-shrink-0">
                                    <i id="identity-${side}-icon" data-lucide="${side === 'front' ? 'contact' : 'scan-line'}" class="w-6 h-6 text-gray-400"></i>
                                    <img id="identity-${side}-preview" class="hidden w-full h-full object-contain" alt="Identity ${side} preview">
                                </div>
                                <div class="min-w-0 flex-1">
                                    <p class="text-sm font-semibold capitalize">${side}</p>
                                    <p id="identity-${side}-status" class="text-[11px] text-gray-500 truncate">Not scanned</p>
                                    <div class="flex gap-1 mt-2 flex-wrap">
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
                                </div>
                            </div>
                            <input id="identity-${side}-input" type="file" accept="image/png,image/jpeg,image/webp" class="hidden" onchange="ClientsPage.handleIdentityFile(event, '${side}')">
                        </div>`).join('')}
                </div>
                <div class="grid grid-cols-1 sm:grid-cols-[1fr_auto] gap-3 items-end">
                    <label class="text-xs font-medium text-gray-600 dark:text-slate-300">
                        Document name
                        <input name="document_name" class="input mt-1" maxlength="120" placeholder="Type — ${safe(ClientsPage.identityClientNameFallback)}" oninput="ClientsPage.identityAutoDocumentName = false">
                    </label>
                    <button id="identity-ocr-button" type="button" class="btn btn-primary" onclick="ClientsPage.scanIdentityDraft()" disabled>
                        <i data-lucide="scan-text" class="w-4 h-4"></i> Read document
                    </button>
                </div>
                <p id="identity-ocr-status" class="text-xs text-gray-500 dark:text-slate-400" aria-live="polite">Scan or import at least one side. Both sides give better results.</p>
                <div class="grid grid-cols-1 sm:grid-cols-2 gap-3">
                    ${field('first_name', 'First name', client.first_name)}
                    ${field('last_name', 'Last name', client.last_name)}
                    ${field('id_type', 'ID type', client.id_type)}
                    ${field('id_number', 'ID number', client.id_number)}
                    ${field('date_of_birth', 'Date of birth', client.date_of_birth, 'date')}
                    ${field('id_expiry_date', 'ID expiry date', client.id_expiry_date, 'date')}
                    ${field('nationality', 'Nationality', client.nationality)}
                    <label class="text-xs font-medium text-gray-600 dark:text-slate-300">
                        Gender
                        <select name="gender" class="input select mt-1">
                            <option value="">Not specified</option>
                            <option value="female" ${client.gender === 'female' ? 'selected' : ''}>Female</option>
                            <option value="male" ${client.gender === 'male' ? 'selected' : ''}>Male</option>
                            <option value="non_binary" ${client.gender === 'non_binary' ? 'selected' : ''}>Non-binary</option>
                            <option value="prefer_not_to_say" ${client.gender === 'prefer_not_to_say' ? 'selected' : ''}>Prefer not to say</option>
                        </select>
                    </label>
                    <label class="text-xs font-medium text-gray-600 dark:text-slate-300 sm:col-span-2">
                        Address
                        <input name="address" class="input mt-1" value="${safe(client.address || '')}">
                    </label>
                </div>
                <div class="flex gap-3 justify-end pt-2">
                    <button type="button" onclick="UI.closeModal()" class="btn btn-ghost">Cancel</button>
                    <button id="identity-profile-save" type="submit" class="btn btn-primary" disabled>
                        <i data-lucide="save" class="w-4 h-4"></i> Save to client
                    </button>
                </div>
            </form>
        `, {
            width: 'max-w-3xl',
            onClose: () => {
                ClientsPage.identityDraft = { front: null, back: null };
                ClientsPage.identityProfilePortrait = '';
                ClientsPage.identityClientNameFallback = '';
                this.identityProfileSnapshot = null;
            }
        });
        lucide.createIcons();
    },

    async saveScannedIdentity(event) {
        event.preventDefault();
        const form = event.target;
        if (!ClientsPage.identityOcrComplete) {
            const recognized = await ClientsPage.scanIdentityDraft();
            if (!recognized) return;
        }
        const documents = ['front', 'back']
            .filter(side => ClientsPage.identityDraft[side]?.data)
            .map(side => ({
                side,
                data: ClientsPage.identityDraft[side].processedData || ClientsPage.identityDraft[side].data
            }));
        const documentName = form.document_name.value.trim();
        if (!documents.length || !documentName) {
            UI.toast('Scan an identity document and confirm its name.', 'warning');
            return;
        }
        const saveButton = document.getElementById('identity-profile-save');
        if (saveButton) saveButton.disabled = true;
        const saved = await App.api(
            'save_identity_documents', this.clientId, documents, documentName,
            ClientsPage.identityProfilePortrait || ''
        );
        if (saved?.success === false) {
            UI.toast(saved.error || 'Could not save the identity document.', 'error');
            if (saveButton) saveButton.disabled = false;
            return;
        }
        const updated = await App.api('update_client', this.clientId, {
            first_name: form.first_name.value.trim(),
            last_name: form.last_name.value.trim(),
            id_type: form.id_type.value.trim(),
            id_number: form.id_number.value.trim(),
            date_of_birth: form.date_of_birth.value,
            id_expiry_date: form.id_expiry_date.value,
            nationality: form.nationality.value.trim(),
            gender: form.gender.value,
            address: form.address.value.trim()
        });
        const analysisStatus = document.getElementById('identity-ocr-status');
        if (analysisStatus) analysisStatus.textContent = 'Document saved. Comparing it locally with the client file…';
        const analysis = await App.api('analyze_all_client_documents', this.clientId);
        UI.closeModal();
        if (updated?.success === false) {
            UI.toast(`Document saved, but profile fields could not be updated: ${updated.error}`, 'warning');
        } else if (analysis?.success === false) {
            UI.toast(`Document saved, but consistency analysis could not finish: ${analysis.error}`, 'warning');
        } else {
            const issueCount = (analysis?.issues || []).length;
            UI.toast(
                issueCount
                    ? `${saved.count} identity image${saved.count === 1 ? '' : 's'} saved; ${issueCount} consistency item${issueCount === 1 ? '' : 's'} require review.`
                    : `${saved.count} identity image${saved.count === 1 ? '' : 's'} saved and checked locally${saved.profile_photo_created ? '; the detected portrait was set as profile photo' : saved.profile_photo_updated ? '; the previous scanned portrait was refreshed' : ''}.`,
                issueCount ? 'warning' : 'success'
            );
        }
        await this.render(this.clientId);
    },

    async handleDocUpload(e) {
        const file = e.target.files[0];
        e.target.value = '';
        if (!file) return;
        const reader = new FileReader();
        reader.onload = async () => {
            await App.api('save_document', this.clientId, reader.result, file.name, 'other');
            if (/\.(pdf|png|jpe?g|webp|tiff?)$/i.test(file.name)) {
                await this.analyzeSavedDocument(file.name);
            } else {
                UI.toast(`Document “${file.name}” uploaded. This file type is not analyzed.`, 'success');
            }
            this.render(this.clientId);
        };
        reader.readAsDataURL(file);
    },

    renameDocument(docId, oldName) {
        const newName = prompt("Enter new document name:", oldName);
        if (newName && newName.trim() !== "" && newName !== oldName) {
            App.api('rename_document', docId, newName.trim()).then(res => {
                if (res.success) {
                    UI.toast('Document renamed successfully', 'success');
                    this.render(this.clientId);
                } else {
                    UI.toast('Failed to rename document: ' + res.error, 'error');
                }
            });
        }
    },

    deleteDocument(docId) {
        UI.confirm('Are you sure you want to delete this document permanently?', async () => {
            UI.toast('Deleting document...', 'info');
            const result = await App.api('delete_document', docId);
            if (result.success) {
                UI.toast('Document deleted', 'success');
                this.render(this.clientId);
            } else {
                UI.toast('Failed to delete: ' + result.error, 'error');
            }
        });
    },


    editClient() {
        UI.showModal('Edit Client', `
            <form onsubmit="ClientDetailPage.saveEdit(event)" class="space-y-4">
                <div class="grid grid-cols-2 gap-3">
                    <div>
                        <label class="text-sm font-medium text-gray-600 dark:text-slate-400 mb-1 block">First Name *</label>
                        <input name="first_name" class="input" required id="edit-first-name">
                    </div>
                    <div>
                        <label class="text-sm font-medium text-gray-600 dark:text-slate-400 mb-1 block">Last Name *</label>
                        <input name="last_name" class="input" required id="edit-last-name">
                    </div>
                </div>
                <div class="grid grid-cols-1 sm:grid-cols-3 gap-3">
                    <div><label class="text-sm font-medium mb-1 block">ID Type</label><input name="id_type" id="edit-id-type" class="input"></div>
                    <div><label class="text-sm font-medium mb-1 block">ID Number</label><input name="id_number" id="edit-id-number" class="input"></div>
                    <div><label class="text-sm font-medium mb-1 block">Date of Birth</label><input name="date_of_birth" id="edit-date-of-birth" type="date" class="input" max="${new Date().toISOString().split('T')[0]}"></div>
                </div>
                <div class="grid grid-cols-2 gap-3">
                    <div><label class="text-sm font-medium mb-1 block">Nationality</label><input name="nationality" id="edit-nationality" class="input"></div>
                    <div><label class="text-sm font-medium mb-1 block">ID Expiry Date</label><input name="id_expiry_date" id="edit-id-expiry-date" type="date" class="input"></div>
                </div>
                <div class="grid grid-cols-1 sm:grid-cols-3 gap-3">
                    <div><label class="text-sm font-medium mb-1 block">Employer</label><input name="employer" id="edit-employer" class="input"></div>
                    <div><label class="text-sm font-medium mb-1 block">Occupation</label><input name="occupation" id="edit-occupation" class="input"></div>
                    <div><label class="text-sm font-medium mb-1 block">Gender</label><select name="gender" id="edit-gender" class="input select"><option value="">Not specified</option><option value="female">Female</option><option value="male">Male</option><option value="non_binary">Non-binary</option><option value="prefer_not_to_say">Prefer not to say</option></select></div>
                </div>
                <div>
                    <label class="text-sm font-medium text-gray-600 dark:text-slate-400 mb-1 block">Address</label>
                    <div class="flex gap-2">
                        <div class="relative flex-1">
                            <input name="address" id="cdetail-address-input" class="input w-full" placeholder="Type to search address…"
                                   oninput="ClientsPage.searchAddress(this.value, 'cdetail-addr-results', 'cdetail-address-input')" autocomplete="off">
                            <div id="cdetail-addr-results" class="absolute z-50 w-full mt-1 rounded-xl overflow-hidden shadow-xl border border-gray-200 dark:border-slate-600 bg-white dark:bg-slate-800 hidden max-h-40 overflow-y-auto"></div>
                        </div>
                        <button type="button" title="View on map" class="btn btn-ghost btn-icon flex-shrink-0 text-blue-500"
                                onclick="ClientsPage.openMapFromInput('cdetail-address-input')">
                            <i data-lucide="map-pin" class="w-4 h-4"></i>
                        </button>
                    </div>
                    <div class="mt-1.5">
                        <input name="address_detail" id="edit-address-detail" class="input text-sm" placeholder="Unit / Floor / Landmark / Additional details…">
                        <p class="text-xs text-gray-400 dark:text-slate-500 mt-0.5">Optional: apartment number, landmark, barangay details, etc.</p>
                    </div>
                </div>
                <div class="grid grid-cols-2 gap-3">
                    <div>
                        <label class="text-sm font-medium text-gray-600 dark:text-slate-400 mb-1 block">Phone</label>
                        <input name="contact" type="tel" class="input" placeholder="+41 79 123 45 67" id="edit-contact">
                    </div>
                    <div>
                        <label class="text-sm font-medium text-gray-600 dark:text-slate-400 mb-1 block">Monthly Income (${UI.currencyCode()})</label>
                        <input name="monthly_income" type="number" step="0.01" min="0" inputmode="decimal" class="input" placeholder="0" id="edit-income">
                    </div>
                </div>
                <div>
                    <label class="text-sm font-medium text-gray-600 dark:text-slate-400 mb-1 block">Email</label>
                    <input name="email" type="email" class="input" placeholder="juan@example.com" id="edit-email">
                </div>
                <div>
                    <label class="text-sm font-medium text-gray-600 dark:text-slate-400 mb-1 block">Notes</label>
                    <textarea name="notes" class="input" rows="3" id="edit-notes"></textarea>
                </div>

                <!-- Social Media Manager -->
                <div>
                    <div class="flex items-center justify-between mb-2">
                        <label class="text-sm font-medium text-gray-600 dark:text-slate-400 flex items-center gap-1.5">
                            <i data-lucide="share-2" class="w-3.5 h-3.5 text-pink-500"></i> Social Media
                        </label>
                        <button type="button" onclick="ClientDetailPage._addSocialRow()"
                            class="flex items-center gap-1 text-xs font-semibold text-blue-500 hover:text-blue-600 transition">
                            <i data-lucide="plus-circle" class="w-3.5 h-3.5"></i> Add
                        </button>
                    </div>
                    <div id="social-media-rows" class="space-y-2">
                        <!-- rows injected by JS -->
                    </div>
                    <p class="text-[10px] text-gray-400 dark:text-slate-500 mt-1.5">Enter the username, not the full URL.</p>
                </div>
                <div class="flex gap-3 justify-end pt-2">
                    <button type="button" onclick="UI.closeModal()" class="btn btn-ghost">Cancel</button>
                    <button type="submit" class="btn btn-primary"><i data-lucide="save" class="w-4 h-4"></i> Save Changes</button>
                </div>
            </form>
        `, { width: 'max-w-2xl' });
        // Pre-fill form with current data
        App.api('get_client', this.clientId).then(c => {
            document.getElementById('edit-first-name').value = c.first_name || '';
            document.getElementById('edit-last-name').value = c.last_name || '';
            document.getElementById('edit-id-type').value = c.id_type || '';
            document.getElementById('edit-id-number').value = c.id_number || '';
            document.getElementById('edit-date-of-birth').value = c.date_of_birth || '';
            document.getElementById('edit-nationality').value = c.nationality || '';
            document.getElementById('edit-id-expiry-date').value = c.id_expiry_date || '';
            document.getElementById('edit-employer').value = c.employer || '';
            document.getElementById('edit-occupation').value = c.occupation || '';
            document.getElementById('edit-gender').value = c.gender || '';
            document.getElementById('cdetail-address-input').value = c.address || '';
            document.getElementById('edit-address-detail').value = c.address_detail || '';
            document.getElementById('edit-contact').value = c.contact || '';
            document.getElementById('edit-income').value = c.monthly_income || '';
            document.getElementById('edit-email').value = c.email || '';
            document.getElementById('edit-notes').value = c.notes || '';
            // Load social media rows
            let sm = [];
            try { sm = JSON.parse(c.social_media || '[]'); } catch (e) { }
            sm.forEach(s => ClientDetailPage._addSocialRow(s.network, s.handle));
            if (sm.length === 0) ClientDetailPage._addSocialRow();
            setTimeout(() => lucide.createIcons(), 50);
        });
    },

    async saveEdit(e) {
        e.preventDefault();
        const form = e.target;
        // Collect social media entries
        const socialMedia = [];
        document.querySelectorAll('.social-row').forEach(row => {
            const network = row.querySelector('.social-network-select')?.value;
            const handle = row.querySelector('.social-handle-input')?.value?.trim();
            if (network && handle) socialMedia.push({ network, handle });
        });

        const result = await App.api('update_client', this.clientId, {
            first_name: form.first_name.value,
            last_name: form.last_name.value,
            address: form.address.value,
            address_detail: form.address_detail?.value || '',
            contact: form.contact.value.trim(),
            email: form.email ? form.email.value : '',
            monthly_income: parseFloat(form.monthly_income.value) || 0,
            id_type: form.id_type.value,
            id_number: form.id_number.value,
            date_of_birth: form.date_of_birth.value,
            id_expiry_date: form.id_expiry_date.value,
            nationality: form.nationality.value,
            employer: form.employer.value,
            occupation: form.occupation.value,
            gender: form.gender.value,
            notes: form.notes.value,
            social_media: JSON.stringify(socialMedia)
        });
        if (result?.success === false) {
            UI.toast(result.error || 'Could not update client.', 'error');
            return;
        }
        UI.closeModal();
        UI.toast('Client updated!', 'success');
        this.render(this.clientId);
    },

    showQuickPaymentForm(loanId, monthlyPayment, outstandingBalance) {
        const today = new Date().toISOString().split('T')[0];
        const outstanding = Math.max(0, outstandingBalance || 0);
        const suggestedAmount = Math.min(monthlyPayment || outstanding, outstanding);
        UI.showModal('Record Payment', `
            <form onsubmit="ClientDetailPage.submitQuickPayment(event, ${loanId})" class="space-y-4">
                <div class="p-3 rounded-xl bg-green-50 dark:bg-green-900/10 border border-green-200 dark:border-green-800/30">
                    <p class="text-xs text-green-700 dark:text-green-400 flex items-center gap-1.5">
                        <i data-lucide="info" class="w-3.5 h-3.5"></i>
                        Recording payment for Loan #${loanId}.
                        ${monthlyPayment > 0 ? `Monthly installment: <strong>${UI.formatCurrency(monthlyPayment)}</strong>` : ''}
                    </p>
                </div>
                <div>
                    <label class="text-sm font-medium text-gray-600 dark:text-slate-400 mb-1 block">Amount (${UI.currencyCode()}) *</label>
                    <input name="amount" type="number" class="input" required min="0.01" max="${outstanding}" step="0.01"
                           value="${suggestedAmount}" placeholder="Enter amount">
                    <p class="text-xs mt-1" style="color:var(--text-tertiary)">Outstanding balance: ${UI.formatCurrency(outstanding)}</p>
                </div>
                <div class="grid grid-cols-2 gap-4">
                    <div>
                        <label class="text-sm font-medium text-gray-600 dark:text-slate-400 mb-1 block">Payment Date *</label>
                        <input name="payment_date" type="date" class="input" required value="${today}">
                    </div>
                    <div>
                        <label class="text-sm font-medium text-gray-600 dark:text-slate-400 mb-1 block">Method *</label>
                        <select name="method" class="input select" required>
                            <option value="cash">Cash</option>
                            <option value="gcash">GCash</option>
                            <option value="bank_transfer">Bank Transfer</option>
                            <option value="check">Check</option>
                        </select>
                    </div>
                </div>
                <div>
                    <label class="text-sm font-medium text-gray-600 dark:text-slate-400 mb-1 block">Notes</label>
                    <input name="notes" class="input" placeholder="Optional notes">
                </div>
                <div class="flex gap-3 justify-end pt-2">
                    <button type="button" onclick="UI.closeModal()" class="btn btn-ghost">Cancel</button>
                    <button type="submit" class="btn btn-success">
                        <i data-lucide="check" class="w-4 h-4"></i> Record Payment
                    </button>
                </div>
            </form>
        `, { width: 'max-w-md' });
        setTimeout(() => lucide.createIcons(), 50);
    },

    async submitQuickPayment(e, loanId) {
        e.preventDefault();
        const form = e.target;
        const result = await App.api('record_payment',
            loanId,
            parseFloat(form.amount.value),
            form.method.value,
            form.payment_date.value,
            form.notes.value
        );
        if (result && result.success === false) {
            UI.toast(result.error || 'Could not record payment.', 'error');
            return;
        }
        UI.closeModal();
        UI.toast('Payment recorded!', 'success');
        this.render(this.clientId);
    },

    showExtendLoanForm(loanId) {
        UI.showModal('Extend Loan Term', `
            <div class="space-y-4">
                <div class="p-3 rounded-xl bg-blue-50 dark:bg-blue-900/10 border border-blue-200 dark:border-blue-800/30">
                    <p class="text-sm text-blue-700 dark:text-blue-400">
                        <i data-lucide="info" class="w-4 h-4 inline mr-1"></i>
                        The remaining balance will be spread over more installments. The contractual total and interest will not increase.
                    </p>
                </div>
                <form onsubmit="ClientDetailPage.submitExtendLoan(event, ${loanId})" class="space-y-4">
                    <div>
                        <label class="text-sm font-medium text-gray-600 dark:text-slate-400 mb-1 block">Additional Months *</label>
                        <input name="additional_months" type="number" class="input" required min="1" max="60" value="3" placeholder="3">
                        <p class="text-xs text-gray-400 dark:text-slate-500 mt-1">How many months to add to the loan term</p>
                    </div>
                    <div class="flex gap-3 justify-end pt-2">
                        <button type="button" onclick="UI.closeModal()" class="btn btn-ghost">Cancel</button>
                        <button type="submit" class="btn btn-primary">
                            <i data-lucide="plus-circle" class="w-4 h-4"></i> Extend Loan
                        </button>
                    </div>
                </form>
            </div>
        `, { width: 'max-w-md' });
        setTimeout(() => lucide.createIcons(), 50);
    },

    async submitExtendLoan(e, loanId) {
        e.preventDefault();
        const form = e.target;
        const additionalMonths = parseInt(form.additional_months.value);
        UI.toast('Extending loan...', 'info');
        const result = await App.api('extend_loan', loanId, additionalMonths);
        if (result && result.success) {
            UI.closeModal();
            UI.toast(`Term extended to ${result.new_term} months. New installment: ${UI.formatCurrency(result.new_monthly_payment)}.`, 'success');
            this.render(this.clientId);
        } else {
            UI.toast('Error: ' + (result?.error || 'Unknown error'), 'error');
        }
    },

    addPenalty(clientId) {
        const loans = [];
        App.api('get_client_loans', clientId).then(clientLoans => {
            const activeOnes = clientLoans.filter(l => l.status === 'active');
            UI.showModal('Add Penalty', `
                <form onsubmit="ClientDetailPage.submitPenalty(event, '${clientId}')" class="space-y-4">
                    <div>
                        <label class="text-sm font-medium text-gray-600 dark:text-slate-400 mb-1 block">Loan *</label>
                        <select name="loan_id" class="input select" required>
                            ${activeOnes.map(l => `<option value="${l.id}">Loan #${l.id} — ${UI.formatCurrency(l.principal)}</option>`).join('')}
                        </select>
                    </div>
                    <div class="grid grid-cols-2 gap-3">
                        <div>
                            <label class="text-sm font-medium text-gray-600 dark:text-slate-400 mb-1 block">Amount (${UI.currencyCode()}) *</label>
                            <input name="amount" type="number" step="0.01" min="0.01" inputmode="decimal" class="input" required placeholder="500.00">
                        </div>
                        <div>
                            <label class="text-sm font-medium text-gray-600 dark:text-slate-400 mb-1 block">Date *</label>
                            <input name="penalty_date" type="date" class="input" value="${new Date().toISOString().split('T')[0]}" required>
                        </div>
                    </div>
                    <div>
                        <label class="text-sm font-medium text-gray-600 dark:text-slate-400 mb-1 block">Reason *</label>
                        <select name="reason" class="input select" required>
                            <option value="late_payment">Late Payment</option>
                            <option value="missed_payment">Missed Payment</option>
                            <option value="early_termination">Early Termination</option>
                            <option value="other">Other</option>
                        </select>
                    </div>
                    <div>
                        <label class="text-sm font-medium text-gray-600 dark:text-slate-400 mb-1 block">Notes</label>
                        <input name="notes" class="input" placeholder="Optional details">
                    </div>
                    <div class="flex gap-3 justify-end pt-2">
                        <button type="button" onclick="UI.closeModal()" class="btn btn-ghost">Cancel</button>
                        <button type="submit" class="btn btn-danger"><i data-lucide="alert-triangle" class="w-4 h-4"></i> Add Penalty</button>
                    </div>
                </form>
            `, { width: 'max-w-md' });
        });
    },

    async submitPenalty(e, clientId) {
        e.preventDefault();
        const form = e.target;
        const result = await App.api('add_penalty',
            parseInt(form.loan_id.value),
            clientId,
            parseFloat(form.amount.value),
            form.reason.value,
            form.notes.value,
            form.penalty_date.value
        );
        if (result && typeof result === 'object' && result.success === false) {
            UI.toast(result.error || 'Unable to add the penalty.', 'error');
            return;
        }
        UI.closeModal();
        UI.toast('Penalty added!', 'warning');
        this.render(this.clientId);
    },

    async updatePenalty(penaltyId, status) {
        await App.api('update_penalty_status', penaltyId, status);
        UI.toast(status === 'paid' ? 'Penalty marked as paid' : 'Penalty waived', 'success');
        this.render(this.clientId);
    },

    // ─── Test Phone Number ────────────────────────────────────────
    testPhoneNumber(phone) {
        if (!phone || phone.trim().length < 4) {
            UI.toast('No valid phone number for this client.', 'warning');
            return;
        }

        // Validation basique du format
        const cleaned = phone.replace(/\s/g, '').replace(/-/g, '');
        const validPattern = /^\+[1-9]\d{7,14}$/;
        if (!validPattern.test(cleaned)) {
            UI.toast('Use an international number such as +41791234567.', 'warning');
            return;
        }

        // Confirmation avant envoi
        UI.showModal('Test Phone Number', `
            <div class="space-y-4">
                <div class="flex items-center gap-3 p-3 rounded-xl" style="background: var(--surface-2);">
                    <div class="w-10 h-10 rounded-xl bg-blue-500/20 flex items-center justify-center flex-shrink-0">
                        <i data-lucide="smartphone" class="w-5 h-5 text-blue-500"></i>
                    </div>
                    <div>
                        <p class="text-sm font-semibold" style="color:var(--text-primary)">Target Number</p>
                        <p class="text-base font-mono font-bold" style="color:var(--accent)">${phone}</p>
                    </div>
                </div>

                <div class="p-3 rounded-xl bg-amber-50 dark:bg-amber-900/10 border border-amber-200 dark:border-amber-800/30">
                    <p class="text-xs text-amber-700 dark:text-amber-400">
                        <i data-lucide="info" class="w-3 h-3 inline mr-1"></i>
                        A test SMS will be sent to this number through your iPhone using Mac Continuity.
                        Make sure your iPhone is connected and SMS Relay is enabled.
                    </p>
                </div>

                <div>
                    <label class="text-xs font-semibold uppercase tracking-wider mb-1.5 block" style="color:var(--text-tertiary)">Message de test</label>
                    <textarea id="test-sms-message" rows="3"
                        class="input w-full font-mono text-sm resize-none"
                        placeholder="Test message">${App.appName} test: this number is configured to receive notifications.</textarea>
                </div>

                <div class="flex gap-3 justify-end pt-2" style="border-top: 0.5px solid var(--surface-2);">
                    <button onclick="UI.closeModal()" class="btn btn-ghost">Cancel</button>
                    <button onclick="ClientDetailPage._doSendTestSms('${phone.replace(/'/g, "\\'")}')"
                        class="btn btn-primary flex items-center gap-2">
                        <i data-lucide="send" class="w-4 h-4"></i>
                        Send Test
                    </button>
                </div>
            </div>
        `, { width: 'max-w-md' });
        setTimeout(() => lucide.createIcons(), 50);
    },

    async _doSendTestSms(phone) {
        const message = document.getElementById('test-sms-message')?.value?.trim();
        if (!message) {
            UI.toast('Please enter a test message.', 'warning');
            return;
        }
        UI.closeModal();
        UI.toast('Envoi du SMS de test…', 'info');
        const result = await App.api('send_sms_via_phone', phone, message);
        if (result && result.success) {
            if (result.method === 'phone_fallback') {
                UI.toast('AppleScript unavailable. Messages opened via sms://; check your iPhone.', 'warning');
            } else {
                UI.toast(`Test SMS sent successfully to ${phone}.`, 'success');
            }
        } else {
            UI.toast('Failed: ' + (result?.error || 'Unknown error'), 'error');
        }
    },

    showRefinanceForm(clientId, activeLoanId) {
        Promise.all([
            App.api('get_loan_rollover_info', activeLoanId),
            App.api('get_settings')
        ]).then(([info, settings]) => {
            const today = new Date().toISOString().split('T')[0];
            const defaultRate = settings.default_interest_rate || '5.0';
            const defaultType = settings.default_interest_type || 'fixed';

            // ── Verrou : 3 mois minimum requis ─────────────────────
            const monthsPaid = info.months_paid || 0;
            const canRenew = info.can_renew;
            const lockBanner = !canRenew ? `
                <div class="p-3 rounded-xl mb-4 border border-red-200 dark:border-red-800/40 bg-red-50 dark:bg-red-900/15 flex items-start gap-3">
                    <i data-lucide="lock" class="w-5 h-5 text-red-500 flex-shrink-0 mt-0.5"></i>
                    <div>
                        <p class="text-sm font-bold text-red-600 dark:text-red-400">Renewal not yet allowed</p>
                        <p class="text-xs text-red-500 dark:text-red-400 mt-0.5">
                            The client must have fully paid at least <strong>3 installments</strong> on the current loan before renewing.
                            Currently: <strong>${monthsPaid}</strong> installment${monthsPaid !== 1 ? 's' : ''} completed.
                            <br>${3 - monthsPaid} more installment${(3 - monthsPaid) !== 1 ? 's' : ''} needed.
                        </p>
                    </div>
                </div>` : '';

            // ── Info solde actuel ───────────────────────────────────
            const balanceBanner = `
                <div class="p-3 rounded-xl mb-4 border border-amber-200 dark:border-amber-800/30 bg-amber-50 dark:bg-amber-900/10">
                    <p class="text-xs font-bold text-amber-700 dark:text-amber-400 mb-1.5">
                        Current Loan #${activeLoanId} — Balance Summary
                    </p>
                    <div class="grid grid-cols-3 gap-2 text-center">
                        <div class="bg-white/60 dark:bg-slate-800/40 rounded-lg p-2">
                            <p class="text-[10px] text-gray-500 dark:text-slate-400 uppercase tracking-wider">Total Due</p>
                            <p class="font-bold text-sm text-gray-800 dark:text-white">${UI.formatCurrency(info.total_due)}</p>
                        </div>
                        <div class="bg-white/60 dark:bg-slate-800/40 rounded-lg p-2">
                            <p class="text-[10px] text-gray-500 dark:text-slate-400 uppercase tracking-wider">Paid</p>
                            <p class="font-bold text-sm text-green-600 dark:text-green-400">${UI.formatCurrency(info.already_paid)}</p>
                        </div>
                        <div class="bg-white/60 dark:bg-slate-800/40 rounded-lg p-2">
                            <p class="font-bold text-sm text-red-500 dark:text-red-400 uppercase tracking-wider">Still Owed</p>
                            <p class="font-bold text-sm text-red-500 dark:text-red-400">${UI.formatCurrency(info.remaining)}</p>
                        </div>
                    </div>
                    <p class="text-[10px] text-amber-600 dark:text-amber-400 mt-2">
                        <i data-lucide="info" class="w-3 h-3 inline mr-1"></i>
                        Installments fully paid: <strong>${monthsPaid}</strong> /
                        Monthly installment: <strong>${UI.formatCurrency(info.monthly_payment)}</strong>
                    </p>
                </div>`;

            UI.showModal('Loan Renewal', `
                ${lockBanner}
                ${balanceBanner}
                <form onsubmit="ClientDetailPage.submitRefinance(event, '${clientId}', ${activeLoanId})" class="space-y-4">
                    <div class="grid grid-cols-2 gap-3">
                        <div>
                            <label class="text-sm font-medium text-gray-600 dark:text-slate-400 mb-1 block">
                                New Total Credit (${UI.currencyCode()}) *
                                <span class="text-[10px] text-gray-400 font-normal block">Full amount of the new loan</span>
                            </label>
                            <input name="principal" type="number" class="input" required min="${info.remaining}" step="0.01"
                                   placeholder="15000" ${!canRenew ? 'disabled' : ''}
                                   oninput="ClientDetailPage.updateRefinancePreview(this.value, ${info.remaining})">
                        </div>
                        <div>
                            <label class="text-sm font-medium text-gray-600 dark:text-slate-400 mb-1 block">
                                Term (months) *
                            </label>
                            <input name="term" type="number" class="input" required min="1" max="60" value="6" ${!canRenew ? 'disabled' : ''}
                                   oninput="ClientDetailPage.updateRefinancePreview(document.querySelector('[name=principal]')?.value, ${info.remaining})">
                        </div>
                    </div>
                    <div class="grid grid-cols-2 gap-3">
                        <div>
                            <label class="text-sm font-medium text-gray-600 dark:text-slate-400 mb-1 block">Interest Rate (%) *</label>
                            <input name="rate" type="number" class="input" required min="0" step="0.01" inputmode="decimal" value="${defaultRate}" ${!canRenew ? 'disabled' : ''}>
                        </div>
                        <div>
                            <label class="text-sm font-medium text-gray-600 dark:text-slate-400 mb-1 block">Interest Type *</label>
                            <select name="interest_type" class="input select" ${!canRenew ? 'disabled' : ''}>
                                <option value="fixed" ${defaultType === 'fixed' ? 'selected' : ''}>Fixed</option>
                                <option value="declining" ${defaultType === 'declining' ? 'selected' : ''}>Declining</option>
                            </select>
                        </div>
                    </div>
                    <div class="grid grid-cols-2 gap-3">
                        <div>
                            <label class="text-sm font-medium text-gray-600 dark:text-slate-400 mb-1 block">Rate Duration</label>
                            <select name="rate_duration" class="input select" ${!canRenew ? 'disabled' : ''}>
                                <option value="monthly" selected>Per Month</option>
                                <option value="total">Total for entire term</option>
                            </select>
                        </div>
                        <div>
                            <label class="text-sm font-medium text-gray-600 dark:text-slate-400 mb-1 block">Start Date *</label>
                            <input name="start_date" type="date" class="input" value="${today}" required ${!canRenew ? 'disabled' : ''}>
                        </div>
                    </div>

                    <!-- Cash Breakdown Preview -->
                    <div id="refinance-preview" class="hidden">
                        <div class="rounded-xl overflow-hidden border border-blue-200 dark:border-blue-800/40">
                            <div class="bg-blue-500 dark:bg-blue-600 px-4 py-2">
                                <p class="text-white font-bold text-sm">Renewal Breakdown</p>
                            </div>
                            <div class="bg-blue-50 dark:bg-blue-900/10 p-4 space-y-2 text-sm" id="refinance-preview-content"></div>
                        </div>
                    </div>

                    <div class="flex gap-3 justify-end pt-2">
                        <button type="button" onclick="UI.closeModal()" class="btn btn-ghost">Cancel</button>
                        <button type="submit" class="btn btn-primary" ${!canRenew ? 'disabled style="opacity:0.5;cursor:not-allowed;"' : ''}>
                            <i data-lucide="refresh-cw" class="w-4 h-4"></i> Create Renewal Loan
                        </button>
                    </div>
                </form>
            `, { width: 'max-w-lg' });
            setTimeout(() => lucide.createIcons(), 50);
        });
    },

    updateRefinancePreview(newCapital, remainingDebt) {
        const principal = parseFloat(newCapital || 0);
        const deduction = parseFloat(remainingDebt || 0);
        const preview = document.getElementById('refinance-preview');
        const content = document.getElementById('refinance-preview-content');
        if (!preview || !content) return;

        if (principal <= 0) {
            preview.classList.add('hidden');
            return;
        }

        const cashToClient = Math.max(0, principal - deduction);
        const insufficient = principal < deduction;
        const termInput = document.querySelector('[name="term"]');
        const term = parseInt(termInput?.value || 6);

        preview.classList.remove('hidden');
        content.innerHTML = `
            <div class="flex justify-between items-center py-1.5">
                <span class="text-gray-600 dark:text-slate-400">New loan total</span>
                <span class="font-bold text-gray-900 dark:text-white">${UI.formatCurrency(principal)}</span>
            </div>
            <div class="flex justify-between items-center py-1.5 border-t border-blue-100 dark:border-blue-800/30">
                <span class="text-gray-600 dark:text-slate-400">
                    <i data-lucide="minus-circle" class="w-3 h-3 inline mr-1 text-red-400"></i>
                    Old loan balance deducted
                </span>
                <span class="font-bold text-red-500 dark:text-red-400">- ${UI.formatCurrency(deduction)}</span>
            </div>
            <div class="flex justify-between items-center py-2 mt-1 rounded-lg px-3 border ${insufficient ? 'bg-red-50 dark:bg-red-900/20 border-red-200 dark:border-red-800/40' : 'bg-green-100 dark:bg-green-900/20 border-green-200 dark:border-green-800/40'}">
                <span class="font-bold ${insufficient ? 'text-red-600 dark:text-red-400' : 'text-green-700 dark:text-green-400'} flex items-center gap-1.5">
                    <i data-lucide="banknote" class="w-4 h-4"></i>
                    ${insufficient ? 'Credit does not cover old balance' : 'Cash to give client'}
                </span>
                <span class="font-bold text-base ${insufficient ? 'text-red-600 dark:text-red-400' : 'text-green-600 dark:text-green-400'}">${UI.formatCurrency(cashToClient)}</span>
            </div>
            <p class="text-[10px] text-gray-400 dark:text-slate-500 mt-2 text-center">
                New loan: ${UI.formatCurrency(principal)} over ${term} month${term !== 1 ? 's' : ''}, interest applied on full amount
            </p>
        `;
        setTimeout(() => lucide.createIcons(), 20);
    },

    async submitRefinance(e, clientId, activeLoanId) {
        e.preventDefault();
        const form = e.target;

        let finalRate = parseFloat(form.rate.value);
        if (form.rate_duration.value === 'monthly') {
            finalRate = finalRate * parseInt(form.term.value);
        }

        const result = await App.api('create_loan',
            clientId,
            parseFloat(form.principal.value),
            finalRate,
            form.interest_type.value,
            parseInt(form.term.value),
            form.start_date.value,
            activeLoanId,
            true  // renewal_mode = True
        );
        if (result && result.loan_id) {
            UI.closeModal();
            UI.toast(
                `Renewal complete. Cash to client: ${UI.formatCurrency(result.cash_given_to_client)}. New loan: ${UI.formatCurrency(result.total_principal)}.`,
                'success'
            );
            App.navigate('loan_detail', { id: result.loan_id });
        } else {
            UI.toast('Error creating renewal loan: ' + (result?.error || 'Unknown'), 'error');
        }
    },

    async openPrintCenter() {
        if (!this.clientId) return;
        const client = await App.api('get_client', this.clientId);
        if (!client) return;

        let html = '<div class="space-y-4 max-h-[60vh] overflow-y-auto pr-2">';
        let itemCount = 0;

        // 1. Documents
        if (client.documents && client.documents.length > 0) {
            const pdfs = client.documents.filter(d => d.file_path && d.file_path.toLowerCase().endsWith('.pdf'));
            if (pdfs.length > 0) {
                html += '<h4 class="font-bold text-gray-800 dark:text-white border-b pb-1">Uploads (PDF)</h4><div class="space-y-2">';
                pdfs.forEach(d => {
                    const desc = d.description || d.file_type;
                    html += `
                        <label class="flex items-center gap-3 p-2 bg-gray-50 dark:bg-slate-800/50 rounded-lg cursor-pointer hover:bg-gray-100 dark:hover:bg-slate-800 transition">
                            <input type="checkbox" class="checkbox print-item-check" data-type="document" data-path="${d.file_path.replace(/\\/g, '\\\\')}">
                            <i data-lucide="file-text" class="w-4 h-4 text-blue-500"></i>
                            <span class="text-sm font-medium flex-1 truncate">${desc}</span>
                        </label>
                    `;
                    itemCount++;
                });
                html += '</div>';
            }
        }

        // 2. Loans & Payments (Contracts & Receipts)
        if (client.loans && client.loans.length > 0) {
            html += '<h4 class="font-bold text-gray-800 dark:text-white border-b pb-1 mt-4">Contracts & Receipts</h4><div class="space-y-2">';
            for (const loan of client.loans) {
                html += `
                    <label class="flex items-center gap-3 p-2 bg-blue-50/50 dark:bg-blue-900/10 rounded-lg cursor-pointer hover:bg-blue-50 dark:hover:bg-blue-900/20 transition">
                        <input type="checkbox" class="checkbox print-item-check" data-type="contract" data-id="${loan.id}">
                        <i data-lucide="file-signature" class="w-4 h-4 text-purple-500"></i>
                        <span class="text-sm font-bold flex-1">Contract - Loan #${loan.id} (${UI.formatCurrency(loan.principal)})</span>
                    </label>
                `;
                itemCount++;

                const loansPayments = await App.api('get_payments', loan.id);
                if (loansPayments && loansPayments.length > 0) {
                    loansPayments.forEach((p, idx) => {
                        html += `
                            <label class="flex items-center gap-3 p-1.5 ml-6 bg-green-50/30 dark:bg-green-900/10 rounded-lg cursor-pointer hover:bg-green-50 dark:hover:bg-green-900/20 transition">
                                <input type="checkbox" class="checkbox print-item-check" data-type="receipt" data-id="${p.id}">
                                <i data-lucide="receipt" class="w-3 h-3 text-emerald-500"></i>
                                <span class="text-xs font-medium flex-1">Receipt - Payment #${p.id} (${UI.formatDateShort(p.payment_date)})</span>
                            </label>
                        `;
                        itemCount++;
                    });
                }
            }
            html += '</div>';
        }

        if (itemCount === 0) {
            html += '<p class="text-sm text-gray-500 text-center py-4">No printable documents or receipts found for this client.</p>';
        }

        html += '</div>';

        html += `
            <div class="mt-4 pt-3 border-t flex justify-between gap-3 items-center">
                <button onclick="document.querySelectorAll('.print-item-check').forEach(cb => cb.checked = true)" class="btn btn-sm btn-ghost text-xs">Select All</button>
                <div class="flex gap-2">
                    <button onclick="UI.closeModal()" class="btn btn-ghost">Cancel</button>
                    <button onclick="ClientDetailPage.submitPrint()" class="btn btn-primary" ${itemCount === 0 ? 'disabled' : ''}>
                        <i data-lucide="printer" class="w-4 h-4"></i> Print Selected
                    </button>
                </div>
            </div>
        `;

        UI.showModal('Print Center', html, { width: 'max-w-xl' });
    },

    async submitPrint() {
        const checkboxes = document.querySelectorAll('.print-item-check:checked');
        if (checkboxes.length === 0) {
            UI.toast('Please select at least one document to print', 'warning');
            return;
        }

        const items = [];
        checkboxes.forEach(cb => {
            const type = cb.getAttribute('data-type');
            if (type === 'document') {
                items.push({ type: 'document', path: cb.getAttribute('data-path') });
            } else {
                items.push({ type: type, id: parseInt(cb.getAttribute('data-id')) });
            }
        });

        UI.toast(`Sending ${items.length} documents to print queue...`, 'info');
        UI.closeModal();

        const result = await App.api('print_multiple_pdfs', items);
        if (result.success) {
            UI.toast(`Opened ${result.count} document(s) for native printing.`, 'success');
        } else {
            UI.toast('Error opening print sequence: ' + result.error, 'error');
        }
    }
};

// ─── Social Networks Config ────────────────────────────────────────────────────
ClientDetailPage._SOCIAL_NETWORKS = [
    {
        id: 'facebook',
        label: 'Facebook',
        icon: 'F',
        placeholder: 'jean.dupont',
        bg: 'rgba(24,119,242,0.12)',
        color: '#1877F2',
        urlFn: h => `https://facebook.com/${h}`
    },
    {
        id: 'messenger',
        label: 'Messenger',
        icon: 'M',
        placeholder: 'jean.dupont',
        bg: 'rgba(0,132,255,0.12)',
        color: '#0084FF',
        urlFn: h => `https://m.me/${h}`
    },
    {
        id: 'instagram',
        label: 'Instagram',
        icon: 'IG',
        placeholder: 'jean_dupont',
        bg: 'rgba(225,48,108,0.12)',
        color: '#E1306C',
        urlFn: h => `https://instagram.com/${h}`
    },
    {
        id: 'tiktok',
        label: 'TikTok',
        icon: 'TT',
        placeholder: 'jean_dupont',
        bg: 'rgba(0,0,0,0.10)',
        color: '#010101',
        urlFn: h => `https://tiktok.com/@${h}`
    },
    {
        id: 'whatsapp',
        label: 'WhatsApp',
        icon: 'WA',
        placeholder: '639171234567',
        bg: 'rgba(37,211,102,0.12)',
        color: '#25D366',
        urlFn: h => `https://wa.me/${h.replace(/[\s+\-()]/g, '')}`
    },
    {
        id: 'viber',
        label: 'Viber',
        icon: 'V',
        placeholder: '639171234567',
        bg: 'rgba(126,58,242,0.12)',
        color: '#7B519D',
        urlFn: h => `viber://chat?number=%2B${h.replace(/[\s+\-()]/g, '')}`
    },
    {
        id: 'twitter',
        label: 'X / Twitter',
        icon: 'X',
        placeholder: 'jean_dupont',
        bg: 'rgba(29,161,242,0.12)',
        color: '#1DA1F2',
        urlFn: h => `https://x.com/${h}`
    },
    {
        id: 'linkedin',
        label: 'LinkedIn',
        icon: 'in',
        placeholder: 'jean-dupont',
        bg: 'rgba(10,102,194,0.12)',
        color: '#0A66C2',
        urlFn: h => `https://linkedin.com/in/${h}`
    },
];

ClientDetailPage._addSocialRow = function (networkId = '', handle = '') {
    const container = document.getElementById('social-media-rows');
    if (!container) return;
    const rowId = 'social-row-' + Date.now() + Math.floor(Math.random() * 1000);
    const options = ClientDetailPage._SOCIAL_NETWORKS.map(n =>
        `<option value="${n.id}" ${n.id === networkId ? 'selected' : ''}>${n.icon} ${n.label}</option>`
    ).join('');
    const net = ClientDetailPage._SOCIAL_NETWORKS.find(n => n.id === networkId);
    const placeholder = net ? net.placeholder : 'Identifiant...';
    const div = document.createElement('div');
    div.className = 'social-row flex items-center gap-2';
    div.id = rowId;
    div.innerHTML = `
        <select class="social-network-select input select flex-shrink-0 text-xs" style="max-width:140px;"
                onchange="ClientDetailPage._updateSocialPlaceholder(this)">
            ${options}
        </select>
        <input class="social-handle-input input flex-1 text-sm" type="text"
               value="${handle.replace(/"/g, '&quot;')}"
               placeholder="${placeholder}">
        <button type="button" onclick="document.getElementById('${rowId}').remove()"
            class="flex-shrink-0 w-7 h-7 rounded-full flex items-center justify-center text-red-400 hover:bg-red-50 dark:hover:bg-red-900/20 hover:text-red-500 transition">
            <i data-lucide="x" class="w-4 h-4"></i>
        </button>
    `;
    container.appendChild(div);
    setTimeout(() => lucide.createIcons(), 20);
};

ClientDetailPage._updateSocialPlaceholder = function (select) {
    const net = ClientDetailPage._SOCIAL_NETWORKS.find(n => n.id === select.value);
    const input = select.closest('.social-row')?.querySelector('.social-handle-input');
    if (input && net) input.placeholder = net.placeholder;
};

ClientDetailPage.openSocialLink = async function (url) {
    if (!url) return;
    // Viber uses a custom scheme — open directly
    if (url.startsWith('viber://')) {
        await App.api('open_file', url);
        return;
    }
    const result = await App.api('open_url', url);
    if (!result || !result.success) {
        UI.toast('Cannot open link: ' + (result?.error || ''), 'error');
    }
};
