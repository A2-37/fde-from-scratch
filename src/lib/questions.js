// The levels of the question bank.
export const ALL_LEVELS = 'All Levels';
export const QUESTION_LEVELS = ['Entry / Mid', 'Mid / Senior'];
// A question for all levels suits every learner, so it matches each filter.
export const levelMatches = (level, wanted) => wanted === 'all' || level === wanted || level === ALL_LEVELS;
