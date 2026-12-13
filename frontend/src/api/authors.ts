/** 书库人物与署名角色契约。 */
import { post } from './client'
import type { AuthorRole } from './books'

export interface Person {
  id: number
  name: string
  aliases: string
  lifespan: string
  bio: string
}
export interface Source { id: number; title: string }
export interface PersonDetail extends Person {
  works: (Source & { kind: string; role: AuthorRole })[]
  books: (Source & { role: AuthorRole })[]
  sources: Source[]
}
export const roles: Record<AuthorRole, string> = {
  author: '著', editor: '编', collator: '校', annotator: '注', translator: '译',
}
export const findAuthors = (keyword: string, page: number, signal?: AbortSignal) =>
  post<{items: Person[]; total: number}>('/books/authors/list', { keyword, page }, { signal })
export const getAuthor = (id: number, signal?: AbortSignal) =>
  post<PersonDetail>('/books/authors/detail', { id }, { signal })
export const saveAuthor = (data: Omit<Person, 'id'> & { id?: number }) =>
  post<Person>('/books/authors/save', data)
export const deleteAuthor = (id: number) => post('/books/authors/delete', { id })
