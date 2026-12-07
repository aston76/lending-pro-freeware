const I18n = {
    language: 'en',
    packs: {
        en: ['Support Lending Pro Freeware','If you appreciate this software, you can buy me a coffee.','Suggested minimum donation: €5.','Later','Buy me a coffee','I made a donation','This reminder appears at most once a week.','Thank you. The next reminder will be in about three months.','Thank you for your support.'],
        fr: ['Soutenir Lending Pro Freeware',"Si vous appréciez mon logiciel, vous pouvez m'offrir un café.",'Don minimum conseillé : 5 €.','Plus tard','Offrir un café',"J'ai fait un don",'Ce rappel apparaît au maximum une fois par semaine.','Merci. Le prochain rappel apparaîtra dans environ trois mois.','Merci pour votre soutien.'],
        es: ['Apoyar Lending Pro Freeware','Si te gusta este programa, puedes invitarme a un café.','Donación mínima sugerida: 5 €.','Más tarde','Invitar a un café','He hecho una donación','Este recordatorio aparece como máximo una vez por semana.','Gracias. El próximo recordatorio aparecerá en unos tres meses.','Gracias por tu apoyo.'],
        de: ['Lending Pro Freeware unterstützen','Wenn Ihnen die Software gefällt, können Sie mir einen Kaffee spendieren.','Empfohlene Mindestspende: 5 €.','Später','Kaffee spendieren','Ich habe gespendet','Diese Erinnerung erscheint höchstens einmal pro Woche.','Danke. Die nächste Erinnerung erscheint in etwa drei Monaten.','Vielen Dank für Ihre Unterstützung.'],
        it: ['Sostieni Lending Pro Freeware','Se apprezzi il software, puoi offrirmi un caffè.','Donazione minima consigliata: 5 €.','Più tardi','Offri un caffè','Ho fatto una donazione','Questo promemoria appare al massimo una volta alla settimana.','Grazie. Il prossimo promemoria apparirà tra circa tre mesi.','Grazie per il tuo sostegno.'],
        pt: ['Apoiar Lending Pro Freeware','Se gosta do software, pode oferecer-me um café.','Doação mínima sugerida: 5 €.','Mais tarde','Oferecer um café','Fiz uma doação','Este lembrete aparece no máximo uma vez por semana.','Obrigado. O próximo lembrete aparecerá dentro de cerca de três meses.','Obrigado pelo seu apoio.'],
        nl: ['Lending Pro Freeware steunen','Als u de software waardeert, kunt u mij op koffie trakteren.','Aanbevolen minimale donatie: € 5.','Later','Koffie aanbieden','Ik heb gedoneerd','Deze herinnering verschijnt maximaal één keer per week.','Bedankt. De volgende herinnering verschijnt over ongeveer drie maanden.','Bedankt voor uw steun.'],
        fil: ['Suportahan ang Lending Pro Freeware','Kung gusto mo ang software, maaari mo akong ilibre ng kape.','Iminungkahing minimum na donasyon: €5.','Mamaya','Maglibre ng kape','Nagbigay ako ng donasyon','Lumalabas ang paalalang ito nang hindi hihigit sa isang beses kada linggo.','Salamat. Lalabas ang susunod na paalala pagkalipas ng humigit-kumulang tatlong buwan.','Salamat sa iyong suporta.'],
        zh: ['支持 Lending Pro Freeware','如果您喜欢这个软件，可以请我喝杯咖啡。','建议最低捐赠：5 欧元。','稍后','请喝咖啡','我已捐赠','此提醒每周最多显示一次。','感谢支持。下次提醒将在大约三个月后显示。','感谢您的支持。'],
        ja: ['Lending Pro Freeware を支援','このソフトウェアが気に入ったら、コーヒーをご支援いただけます。','推奨最低寄付額：5ユーロ。','後で','コーヒーを贈る','寄付しました','この通知は週に1回まで表示されます。','ありがとうございます。次回の通知は約3か月後に表示されます。','ご支援ありがとうございます。'],
        ko: ['Lending Pro Freeware 후원','이 소프트웨어가 마음에 드시면 커피 한 잔을 후원해 주세요.','권장 최소 후원금: 5유로.','나중에','커피 후원','후원했습니다','이 알림은 일주일에 한 번만 표시됩니다.','감사합니다. 다음 알림은 약 3개월 후에 표시됩니다.','후원해 주셔서 감사합니다.'],
        ar: ['دعم Lending Pro Freeware','إذا أعجبك البرنامج، يمكنك دعوتي إلى فنجان قهوة.','الحد الأدنى المقترح للتبرع: 5 يورو.','لاحقاً','قدّم قهوة','لقد تبرعت','يظهر هذا التذكير مرة واحدة أسبوعياً كحد أقصى.','شكراً لك. سيظهر التذكير التالي بعد نحو ثلاثة أشهر.','شكراً لدعمك.'],
        hi: ['Lending Pro Freeware का समर्थन करें','यदि आपको यह सॉफ्टवेयर पसंद है, तो आप मुझे कॉफी पिला सकते हैं।','सुझाया गया न्यूनतम दान: €5।','बाद में','कॉफी दें','मैंने दान किया है','यह रिमाइंडर सप्ताह में अधिकतम एक बार दिखाई देता है।','धन्यवाद। अगला रिमाइंडर लगभग तीन महीने बाद दिखाई देगा।','आपके समर्थन के लिए धन्यवाद।'],
        th: ['สนับสนุน Lending Pro Freeware','หากคุณชอบซอฟต์แวร์นี้ คุณสามารถเลี้ยงกาแฟฉันได้','เงินบริจาคขั้นต่ำที่แนะนำ: €5','ภายหลัง','เลี้ยงกาแฟ','ฉันบริจาคแล้ว','การแจ้งเตือนนี้จะแสดงไม่เกินสัปดาห์ละครั้ง','ขอบคุณ การแจ้งเตือนครั้งถัดไปจะแสดงในอีกประมาณสามเดือน','ขอบคุณสำหรับการสนับสนุน'],
        ms: ['Sokong Lending Pro Freeware','Jika anda menghargai perisian ini, anda boleh belanja saya kopi.','Derma minimum dicadangkan: €5.','Nanti','Belanja kopi','Saya telah menderma','Peringatan ini muncul paling banyak sekali seminggu.','Terima kasih. Peringatan seterusnya akan muncul dalam kira-kira tiga bulan.','Terima kasih atas sokongan anda.'],
        id: ['Dukung Lending Pro Freeware','Jika Anda menyukai perangkat lunak ini, Anda dapat mentraktir saya kopi.','Donasi minimum yang disarankan: €5.','Nanti','Traktir kopi','Saya telah berdonasi','Pengingat ini muncul paling banyak sekali seminggu.','Terima kasih. Pengingat berikutnya akan muncul sekitar tiga bulan lagi.','Terima kasih atas dukungan Anda.'],
        vi: ['Ủng hộ Lending Pro Freeware','Nếu bạn thích phần mềm này, bạn có thể mời tôi một ly cà phê.','Mức ủng hộ tối thiểu đề xuất: 5 €.','Để sau','Mời cà phê','Tôi đã ủng hộ','Lời nhắc này xuất hiện tối đa một lần mỗi tuần.','Cảm ơn bạn. Lời nhắc tiếp theo sẽ xuất hiện sau khoảng ba tháng.','Cảm ơn sự ủng hộ của bạn.']
    },
    keys: ['title','message','minimum','later','coffee','donated','weekly','quarterly','thanks'],
    extra: {
        en: {
            support: 'Support the software',
            supportDescription: 'Help keep Lending Pro Freeware available for free.'
        },
        fr: {
            support: 'Soutenir le logiciel',
            supportDescription: 'Aidez à maintenir Lending Pro Freeware disponible gratuitement.'
        }
    },
    // ── Full interface translation ───────────────────────────────────────
    // English is the source language written in the page templates. Each
    // web/locales/<lang>.js file registers an { "English text": "translation" }
    // dictionary. Keys may contain {0}, {1}… placeholders for dynamic values.
    // A MutationObserver translates every rendered text node, placeholder,
    // title and aria-label, so page modules keep their plain English markup.
    FULL_UI_LANGUAGES: ['en', 'fr', 'es', 'de', 'pt', 'fil', 'zh'],
    LOCALES: {
        en: 'en-US', fr: 'fr-FR', es: 'es-ES', de: 'de-DE', it: 'it-IT', pt: 'pt-BR',
        nl: 'nl-NL', fil: 'fil-PH', zh: 'zh-CN', ja: 'ja-JP', ko: 'ko-KR', ar: 'ar',
        hi: 'hi-IN', th: 'th-TH', ms: 'ms-MY', id: 'id-ID', vi: 'vi-VN'
    },
    dictionaries: {},
    templates: {},
    _original: new WeakMap(),
    _applied: new WeakMap(),
    _observer: null,
    _ATTRS: ['placeholder', 'title', 'aria-label', 'alt'],
    _SKIP: new Set(['SCRIPT', 'STYLE', 'TEXTAREA', 'CODE', 'PRE', 'NOSCRIPT', 'SVG', 'CANVAS']),

    _norm(text) {
        return String(text).replace(/\s+/g, ' ').trim();
    },

    register(code, dictionary) {
        const map = new Map();
        const templates = [];
        Object.entries(dictionary || {}).forEach(([source, target]) => {
            if (!target) return;
            const key = this._norm(source);
            if (/\{\d+\}/.test(key)) {
                const pattern = key
                    .split(/(\{\d+\})/)
                    .map(part => /^\{\d+\}$/.test(part)
                        ? '([\\s\\S]+?)'
                        : part.replace(/[.*+?^${}()|[\]\\]/g, '\\$&'))
                    .join('');
                const order = (key.match(/\{(\d+)\}/g) || []).map(token => Number(token.slice(1, -1)));
                templates.push({
                    regex: new RegExp(`^${pattern}$`),
                    order,
                    target,
                    weight: key.replace(/\{\d+\}/g, '').length
                });
            } else {
                map.set(key, target);
            }
        });
        templates.sort((a, b) => b.weight - a.weight);
        this.dictionaries[code] = map;
        this.templates[code] = templates;
    },

    hasFullTranslation(code) {
        return code === 'en' || Boolean(this.dictionaries[code]);
    },

    locale() {
        const preferred = (navigator.language || '').toLowerCase();
        if (preferred.split('-')[0] === this.language && preferred.includes('-')) return navigator.language;
        return this.LOCALES[this.language] || 'en-US';
    },

    /** Translate one English UI string. Returns the input when no translation exists. */
    tr(text) {
        if (this.language === 'en' || text == null) return text;
        const map = this.dictionaries[this.language] || new Map();
        const raw = String(text);
        const key = this._norm(raw);
        if (!key || !/[A-Za-z]/.test(key)) return raw;
        if (map.has(key)) return map.get(key);
        // Donation reminder strings come from the built-in packs (all languages).
        const packIndex = this.packs.en.indexOf(key);
        if (packIndex >= 0 && this.packs[this.language]) return this.packs[this.language][packIndex];
        // "Quoted", trailing-colon or parenthesised labels reuse the bare translation.
        const wrapped = /^([\s"“«(]*)(.*?)([\s"”»):.]*)$/.exec(key);
        if (wrapped && wrapped[2] !== key && map.has(wrapped[2])) {
            return wrapped[1] + map.get(wrapped[2]) + wrapped[3];
        }
        // Labels suffixed with a currency code, e.g. "Principal (PHP) *".
        const currencyLabel = /^(.*?) \(([A-Z]{3})\)( \*)?$/.exec(key);
        if (currencyLabel && map.has(currencyLabel[1])) {
            return `${map.get(currencyLabel[1])} (${currencyLabel[2]})${currencyLabel[3] || ''}`;
        }
        for (const template of this.templates[this.language] || []) {
            const match = template.regex.exec(key);
            if (!match) continue;
            const values = {};
            template.order.forEach((index, position) => {
                const value = match[position + 1];
                values[index] = map.get(value.trim()) ?? value;
            });
            return template.target.replace(/\{(\d+)\}/g, (_, index) => values[index] ?? '');
        }
        return raw;
    },

    _translateText(node) {
        const current = node.nodeValue;
        if (!current) return;
        let source = current;
        if (this._applied.get(node) === current) {
            source = this._original.get(node) ?? current;
        }
        if (!/[A-Za-z]/.test(source)) return;
        const core = source.trim();
        if (!core) return;
        const translated = this.language === 'en' ? core : this.tr(core);
        const lead = source.match(/^\s*/)[0];
        const trail = source.match(/\s*$/)[0];
        const next = lead + translated + trail;
        this._original.set(node, source);
        this._applied.set(node, next);
        if (next !== current) node.nodeValue = next;
    },

    _translateAttributes(element) {
        this._ATTRS.forEach(name => {
            if (!element.hasAttribute(name)) return;
            const store = `i18nSrc${name.replace(/[^a-z]/g, '')}`;
            const current = element.getAttribute(name);
            const source = element.dataset[`${store}Out`] === current
                ? element.dataset[store]
                : current;
            const translated = this.language === 'en' ? source : this.tr(source);
            element.dataset[store] = source;
            element.dataset[`${store}Out`] = translated;
            if (translated !== current) element.setAttribute(name, translated);
        });
    },

    _skipped(element) {
        return !element || this._SKIP.has(element.nodeName.toUpperCase())
            || element.closest('[data-i18n-skip], [contenteditable="true"]');
    },

    translateTree(root = document.body) {
        if (!root) return;
        if (root.nodeType === Node.TEXT_NODE) {
            if (!this._skipped(root.parentElement)) this._translateText(root);
            return;
        }
        if (root.nodeType !== Node.ELEMENT_NODE || this._skipped(root)) return;
        this._translateAttributes(root);
        const walker = document.createTreeWalker(root, NodeFilter.SHOW_ELEMENT | NodeFilter.SHOW_TEXT, {
            acceptNode: node => {
                if (node.nodeType === Node.ELEMENT_NODE) {
                    return this._SKIP.has(node.nodeName.toUpperCase()) || node.hasAttribute('data-i18n-skip')
                        ? NodeFilter.FILTER_REJECT
                        : NodeFilter.FILTER_ACCEPT;
                }
                return NodeFilter.FILTER_ACCEPT;
            }
        });
        let node = walker.nextNode();
        while (node) {
            if (node.nodeType === Node.TEXT_NODE) this._translateText(node);
            else this._translateAttributes(node);
            node = walker.nextNode();
        }
    },

    observe() {
        if (this._observer || typeof MutationObserver === 'undefined' || !document.body) return;
        this._observer = new MutationObserver(mutations => {
            if (this.language === 'en') return;
            mutations.forEach(mutation => {
                if (mutation.type === 'characterData') {
                    this.translateTree(mutation.target);
                } else if (mutation.type === 'attributes') {
                    if (!this._skipped(mutation.target)) this._translateAttributes(mutation.target);
                } else {
                    mutation.addedNodes.forEach(node => this.translateTree(node));
                }
            });
        });
        this._observer.observe(document.body, {
            childList: true,
            subtree: true,
            characterData: true,
            attributes: true,
            attributeFilter: this._ATTRS
        });
    },

    _wrapDialogs() {
        if (this._dialogsWrapped) return;
        this._dialogsWrapped = true;
        ['alert', 'confirm', 'prompt'].forEach(name => {
            const native = window[name].bind(window);
            window[name] = (message, ...rest) => native(this.tr(message), ...rest);
        });
    },

    setLanguage(code) {
        const value = String(code || 'en').split('-')[0].toLowerCase();
        const previous = this.language;
        this.language = this.packs[value] || this.dictionaries[value] ? value : 'en';
        document.documentElement.lang = this.language;
        document.documentElement.dir = this.language === 'ar' ? 'rtl' : 'ltr';
        try { localStorage.setItem('lending-pro-language', this.language); } catch (error) { /* storage unavailable */ }
        this._wrapDialogs();
        this.observe();
        if (previous !== this.language) {
            this.translateTree(document.body);
            if (typeof App !== 'undefined' && App.currentPage && App._initialized) {
                App.navigate(App.currentPage, App.currentParams);
            }
        }
    },

    t(key) {
        const index = this.keys.indexOf(key);
        const pack = this.packs[this.language] || this.packs.en;
        return index < 0 ? key : pack[index];
    },
    x(key) {
        return (this.extra[this.language] || this.extra.en)[key] || this.extra.en[key];
    }
};
