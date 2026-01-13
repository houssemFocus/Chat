export type Language = 'en' | 'fr';

export interface Translations {
  // Settings
  settings: string;
  appearance: string;
  theme: string;
  dark: string;
  light: string;
  chooseColorScheme: string;
  language: string;
  interfaceLanguage: string;
  chooseLanguage: string;
  responseCreativity: string;
  temperature: string;
  precise: string;
  focused: string;
  balanced: string;
  creative: string;
  inventive: string;
  temperatureHint: string;
  modelSelection: string;
  refresh: string;
  searchModels: string;
  modelsAvailable: string;
  showingModels: string;
  loadingModels: string;
  noModelsAvailable: string;
  noModelsMatching: string;
  vision: string;
  cancel: string;
  saveSettings: string;
  logout: string;
  confirmLogout: string;
  logoutMessage: string;
  registrationTokens: string;
  users: string;
  general: string;
  
  // Sidebar
  newChat: string;
  conversations: string;
  deleteConversation: string;
  deleteConversationMessage: string;
  delete: string;
  noConversationsYet: string;
  clickNewChatToStart: string;
  myFiles: string;
  shareConversation: string;
  shareLinkCopied: string;
  today: string;
  yesterday: string;
  daysAgo: string;
  
  // Chat
  typeMessage: string;
  send: string;
  thinking: string;
  webSearch: string;
  webSearchEnabled: string;
  webSearchDisabled: string;
  webSearchManagedByAgent: string;
  agenticMode: string;
  agenticModeEnabled: string;
  agenticModeDisabled: string;
  enhancePrompt: string;
  enhancingPrompt: string;
  stopGeneration: string;
  dropFilesHere: string;
  imagesPdfsSupported: string;
  summary: string;
  generatingSummary: string;
  insertIntoMessage: string;
  copyToClipboard: string;
  
  // Common
  confirm: string;
  yes: string;
  no: string;
  error: string;
  success: string;
  loading: string;

  // Inference Backend
  inferenceBackend: string;
  selectBackend: string;
  backendHint: string;
  vllmServerUrl: string;
  vllmModel: string;
  vllmModelHint: string;
}

export const translations: Record<Language, Translations> = {
  en: {
    // Settings
    settings: 'Settings',
    appearance: 'Appearance',
    theme: 'Theme',
    dark: 'Dark',
    light: 'Light',
    chooseColorScheme: 'Choose your preferred color scheme',
    language: 'Language',
    interfaceLanguage: 'Interface Language',
    chooseLanguage: 'Choose your preferred language',
    responseCreativity: 'Response Creativity',
    temperature: 'Temperature',
    precise: 'Precise',
    focused: 'Focused',
    balanced: 'Balanced',
    creative: 'Creative',
    inventive: 'Inventive',
    temperatureHint: 'Lower values make responses more focused and deterministic, higher values increase creativity and randomness',
    modelSelection: 'Model Selection',
    refresh: 'Refresh',
    searchModels: 'Search models...',
    modelsAvailable: 'models available',
    showingModels: 'Showing',
    loadingModels: 'Loading models...',
    noModelsAvailable: 'No models available',
    noModelsMatching: 'No models matching',
    vision: 'Vision',
    cancel: 'Cancel',
    saveSettings: 'Save Settings',
    logout: 'Logout',
    confirmLogout: 'Logout',
    logoutMessage: 'Are you sure you want to logout?',
    registrationTokens: 'Registration Tokens',
    users: 'Users',
    general: 'General',
    
    // Sidebar
    newChat: 'New Chat',
    conversations: 'Conversations',
    deleteConversation: 'Delete Conversation',
    deleteConversationMessage: 'Are you sure you want to delete this conversation? This action cannot be undone.',
    delete: 'Delete',
    noConversationsYet: 'No conversations yet',
    clickNewChatToStart: 'Click "New Chat" to start',
    myFiles: 'My Files',
    shareConversation: 'Share conversation',
    shareLinkCopied: 'Share link copied to clipboard!',
    today: 'Today',
    yesterday: 'Yesterday',
    daysAgo: 'days ago',
    
    // Chat
    typeMessage: 'Type your message... (Shift+Enter for new line)',
    send: 'Send',
    thinking: 'Thinking',
    webSearch: 'Web Search',
    webSearchEnabled: 'Web search enabled',
    webSearchDisabled: 'Web search disabled',
    webSearchManagedByAgent: 'Web search managed by agent',
    agenticMode: 'Agentic Mode',
    agenticModeEnabled: 'Agentic mode enabled (AI decides when to search)',
    agenticModeDisabled: 'Agentic mode disabled',
    enhancePrompt: 'Enhance this prompt using the selected model',
    enhancingPrompt: 'Enhancing prompt...',
    stopGeneration: 'Stop generation',
    dropFilesHere: 'Drop files here',
    imagesPdfsSupported: 'Images & PDFs supported',
    summary: 'Summary',
    generatingSummary: 'Generating summary...',
    insertIntoMessage: 'Insert into message',
    copyToClipboard: 'Copy to clipboard',

    // Common
    confirm: 'Confirm',
    yes: 'Yes',
    no: 'No',
    error: 'Error',
    success: 'Success',
    loading: 'Loading...',

    // Inference Backend
    inferenceBackend: 'Inference Backend',
    selectBackend: 'Select Backend',
    backendHint: 'Ollama for local models, vLLM for high-performance inference with quantized models',
    vllmServerUrl: 'vLLM Server URL',
    vllmModel: 'vLLM Model',
    vllmModelHint: 'Model name as loaded in vLLM server (e.g., Qwen/Qwen3-32B-AWQ)',
  },
  fr: {
    // Settings
    settings: 'Paramètres',
    appearance: 'Apparence',
    theme: 'Thème',
    dark: 'Sombre',
    light: 'Clair',
    chooseColorScheme: 'Choisissez votre schéma de couleurs préféré',
    language: 'Langue',
    interfaceLanguage: 'Langue de l\'interface',
    chooseLanguage: 'Choisissez votre langue préférée',
    responseCreativity: 'Créativité des réponses',
    temperature: 'Température',
    precise: 'Précis',
    focused: 'Concentré',
    balanced: 'Équilibré',
    creative: 'Créatif',
    inventive: 'Inventif',
    temperatureHint: 'Les valeurs basses rendent les réponses plus concentrées et déterministes, les valeurs élevées augmentent la créativité',
    modelSelection: 'Sélection du modèle',
    refresh: 'Actualiser',
    searchModels: 'Rechercher des modèles...',
    modelsAvailable: 'modèles disponibles',
    showingModels: 'Affichage de',
    loadingModels: 'Chargement des modèles...',
    noModelsAvailable: 'Aucun modèle disponible',
    noModelsMatching: 'Aucun modèle correspondant à',
    vision: 'Vision',
    cancel: 'Annuler',
    saveSettings: 'Enregistrer',
    logout: 'Déconnexion',
    confirmLogout: 'Déconnexion',
    logoutMessage: 'Êtes-vous sûr de vouloir vous déconnecter ?',
    registrationTokens: 'Jetons d\'inscription',
    users: 'Utilisateurs',
    general: 'Général',
    
    // Sidebar
    newChat: 'Nouvelle conversation',
    conversations: 'Conversations',
    deleteConversation: 'Supprimer la conversation',
    deleteConversationMessage: 'Êtes-vous sûr de vouloir supprimer cette conversation ? Cette action est irréversible.',
    delete: 'Supprimer',
    noConversationsYet: 'Aucune conversation',
    clickNewChatToStart: 'Cliquez sur "Nouvelle conversation" pour commencer',
    myFiles: 'Mes fichiers',
    shareConversation: 'Partager la conversation',
    shareLinkCopied: 'Lien de partage copié !',
    today: 'Aujourd\'hui',
    yesterday: 'Hier',
    daysAgo: 'jours',

    // Chat
    typeMessage: 'Tapez votre message... (Maj+Entrée pour nouvelle ligne)',
    send: 'Envoyer',
    thinking: 'Réflexion',
    webSearch: 'Recherche Web',
    webSearchEnabled: 'Recherche web activée',
    webSearchDisabled: 'Recherche web désactivée',
    webSearchManagedByAgent: 'Recherche web gérée par l\'agent',
    agenticMode: 'Mode Agentique',
    agenticModeEnabled: 'Mode agentique activé (l\'IA décide quand chercher)',
    agenticModeDisabled: 'Mode agentique désactivé',
    enhancePrompt: 'Améliorer ce prompt avec le modèle sélectionné',
    enhancingPrompt: 'Amélioration du prompt...',
    stopGeneration: 'Arrêter la génération',
    dropFilesHere: 'Déposez les fichiers ici',
    imagesPdfsSupported: 'Images et PDFs supportés',
    summary: 'Résumé',
    generatingSummary: 'Génération du résumé...',
    insertIntoMessage: 'Insérer dans le message',
    copyToClipboard: 'Copier dans le presse-papiers',

    // Common
    confirm: 'Confirmer',
    yes: 'Oui',
    no: 'Non',
    error: 'Erreur',
    success: 'Succès',
    loading: 'Chargement...',

    // Inference Backend
    inferenceBackend: 'Backend d\'inférence',
    selectBackend: 'Sélectionner le backend',
    backendHint: 'Ollama pour les modèles locaux, vLLM pour l\'inférence haute performance avec modèles quantifiés',
    vllmServerUrl: 'URL du serveur vLLM',
    vllmModel: 'Modèle vLLM',
    vllmModelHint: 'Nom du modèle chargé dans le serveur vLLM (ex: Qwen/Qwen3-32B-AWQ)',
  },
};

