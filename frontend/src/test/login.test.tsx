import { render, screen } from '@testing-library/react'
import { MemoryRouter } from 'react-router-dom'
import { Login } from '../pages'

test('renders login form', () => {
  render(<MemoryRouter><Login /></MemoryRouter>)
  expect(screen.getByText('AML Transaction Investigator')).toBeInTheDocument()
  expect(screen.getByText('Sign in')).toBeInTheDocument()
})