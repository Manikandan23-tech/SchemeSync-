
const STUDENT_NAME_KEY = "eduguide.studentName";

export function getStudentName(): string {
  return localStorage.getItem(STUDENT_NAME_KEY) ?? "";
}

export function storeStudentName(name: string): void {
  localStorage.setItem(STUDENT_NAME_KEY, name.trim());
}
