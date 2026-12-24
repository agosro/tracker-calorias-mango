import type { Nutrition } from './chat.ts'
import { request } from './client.ts'

export type Category = '' | 'postres' | 'desayunos'

export interface RecipeInput {
  name: string
  ingredients_text: string
  servings: number
  final_weight: number | null
  category: Category
}

export interface Recipe extends RecipeInput {
  id: string
  weight: number
  ingredients: (Nutrition & { name: string; grams: number; estimated: boolean })[]
  total: Nutrition
  per_serving: Nutrition
  per_100g: Nutrition
  high_protein: boolean
}

export function getRecipes() {
  return request<Recipe[]>('GET', '/recipes')
}

/** Crea la receta, o la reemplaza si tiene id. La IA del chat lee los ingredientes. */
export function saveRecipe(recipe: RecipeInput, id?: string) {
  return id
    ? request<Recipe>('PUT', `/chat/recipes/${id}`, recipe)
    : request<Recipe>('POST', '/chat/recipes', recipe)
}

export function deleteRecipe(id: string) {
  return request<null>('DELETE', `/recipes/${id}`)
}
